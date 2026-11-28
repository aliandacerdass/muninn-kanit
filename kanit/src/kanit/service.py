"""Proof service: every expert change in Muninn is signed on-chain first, then written to the database.

Order matters: if the chain rejects, the database is untouched. The "previous fingerprint" sent
on-chain is computed from the record currently in the database. If the database was edited behind
the app's back, it no longer matches the chain and the program rejects the change (StaleHead):
no new version can be built on tampered data.
"""

import json
import os
import uuid
from pathlib import Path

from solders.keypair import Keypair
from solders.pubkey import Pubkey

from . import chain as ch
from .fingerprint import EMPTY, fingerprint, name_hash, new_salt, record_id
from .store import Store

STATUS_FOR_ACTION = {ch.APPROVE: "approved", ch.REJECT: "rejected"}


def home() -> Path:
    return Path(os.environ.get("KANIT_HOME", Path.home() / ".config" / "muninn-kanit"))


def load_keypair(path: Path) -> Keypair:
    return Keypair.from_bytes(bytes(json.loads(path.read_text())))


def save_keypair(path: Path, kp: Keypair) -> None:
    path.write_text(json.dumps(list(bytes(kp))))
    path.chmod(0o600)


class Kanit:
    """One organization's Muninn copy plus its on-chain proof record."""

    def __init__(self, base: Path | None = None, rpc_url: str | None = None):
        self.base = base or home()
        self.base.mkdir(parents=True, exist_ok=True)
        self.config = json.loads((self.base / "config.json").read_text()) if (self.base / "config.json").exists() else {}
        self.chain = ch.Chain(rpc_url or os.environ.get("KANIT_RPC", self.config.get("rpc", "http://127.0.0.1:8899")))
        self.store = Store(str(self.base / "muninn.db"))

    # ----- identities -----
    def key(self, name: str) -> Keypair:
        return load_keypair(self.base / "keys" / f"{name}.json")

    @property
    def admin(self) -> Keypair:
        return self.key("admin")

    @property
    def org(self) -> Pubkey:
        return ch.org_pda(self.admin.pubkey())

    def experts(self) -> dict[str, str]:
        """Name -> public key. Names never go on-chain; they stay in the organization's own config."""
        return self.config.get("experts", {})

    def name_of(self, pubkey: str) -> str:
        return next((n for n, k in self.experts().items() if k == pubkey), pubkey[:4] + "…" + pubkey[-4:])

    # ----- setup -----
    def setup(self, org_name: str, expert_names: list[str], funder: Keypair) -> None:
        (self.base / "keys").mkdir(exist_ok=True)
        names = ["admin", *expert_names]
        for n in names:
            p = self.base / "keys" / f"{n}.json"
            if not p.exists():
                save_keypair(p, Keypair())
        self.chain.send([funder], [ch.ix_transfer(funder.pubkey(), self.key(n).pubkey(), 50_000_000) for n in names])
        admin = self.admin
        if not self.chain.account(self.org):
            self.chain.send([admin], [ch.ix_init_org(admin.pubkey(), name_hash(org_name))])
        for n in expert_names:
            k = self.key(n).pubkey()
            if not self.chain.account(ch.expert_pda(self.org, k)):
                self.chain.send([admin], [ch.ix_add_expert(admin.pubkey(), k)])
        self.config = {"org_name": org_name, "rpc": self.chain.url,
                       "experts": {n: str(self.key(n).pubkey()) for n in expert_names}}
        (self.base / "config.json").write_text(json.dumps(self.config, ensure_ascii=False, indent=2))

    def revoke(self, name: str) -> str:
        return self.chain.send([self.admin], [ch.ix_revoke_expert(self.admin.pubkey(), self.key(name).pubkey())])

    def record_account(self, did: str):
        """The record's head account on-chain (holds its version and last fingerprint)."""
        return ch.record_pda(self.org, record_id(did))

    def reinstate(self, name: str) -> str:
        return self.chain.send([self.admin], [ch.ix_reinstate_expert(self.admin.pubkey(), self.key(name).pubkey())])

    # ----- changes -----
    def _fp(self, d: dict) -> bytes:
        salt = self.store.salt(d["id"])
        return fingerprint(d, salt) if salt else EMPTY

    def create(self, expert: str, node_id: str, text: str) -> tuple[dict, str]:
        """Chain first: the record is written to the database only after the chain accepted it."""
        with self.store.lock:
            self.store.get_node(node_id)
            draft = {"id": str(uuid.uuid4()), "node_id": node_id, "text": text, "status": "candidate"}
            salt = new_salt()
            sig = self._send(expert, draft["id"], ch.CREATE, EMPTY, fingerprint(draft, salt))
            return self.store.insert_decision(node_id, text, salt, did=draft["id"]), sig

    def change(self, expert: str, did: str, action: int, **fields) -> tuple[dict, str]:
        """Edit / approve / reject / move: chain first, then database."""
        with self.store.lock:
            cur = self.store.get_decision(did)
            if action in STATUS_FOR_ACTION:
                fields["status"] = STATUS_FOR_ACTION[action]
            nxt = {**cur, **fields}
            sig = self._send(expert, did, action, self._fp(cur), self._fp(nxt))  # erased: no salt -> EMPTY, chain says RecordErased
            return self.store._set(did, **fields), sig

    def erase(self, expert: str, did: str) -> tuple[dict, str]:
        with self.store.lock:
            cur = self.store.get_decision(did)
            sig = self._send(expert, did, ch.ERASE, self._fp(cur), EMPTY)
            return self.store.erase(did), sig

    def _send(self, expert: str, did: str, action: int, prev: bytes, new: bytes) -> str:
        kp = self.key(expert)
        return self.chain.send([kp], [ch.ix_record_change(kp.pubkey(), self.org, record_id(did), action, prev, new)])

    # ----- verification -----
    def verify(self, did: str) -> dict:
        d = self.store.get_decision(did)
        head = self.chain.record_head(self.org, record_id(did))
        if not head:
            return {"status": "unanchored", "message": "This record is not on-chain."}
        base = {"version": head["version"], "last_expert": self.name_of(head["last_expert"]),
                "updated_at": head["updated_at"], "chain_hash": head["head"].hex()}
        if head["last_action"] == ch.ERASE:
            return {**base, "status": "erased", "message": "Erased (GDPR/KVKK). Only the erase event remains on-chain."}
        local = self._fp(d)
        if local == head["head"]:
            return {**base, "status": "ok", "local_hash": local.hex(),
                    "message": f"Identical to on-chain v{head['version']}."}
        return {**base, "status": "tampered", "local_hash": local.hex(),
                "message": "The database content does not match the signed version on-chain."}

    def history(self, did: str) -> list[dict]:
        events = self.chain.history(self.org, record_id(did))
        for e in events:
            e["expert_name"] = self.name_of(e["expert"])
        return events
