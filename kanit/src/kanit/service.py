"""Kanıt servisi: Muninn'deki her uzman değişikliğini önce zincire imzalatır, sonra veritabanına yazar.

Sıra önemli: zincir reddederse veritabanı değişmez. Zincire "önceki parmak izi" olarak veritabanındaki
mevcut kaydın parmak izi gönderilir. Veritabanı gizlice değiştirildiyse bu parmak izi zincirdekiyle
eşleşmez ve program değişikliği StaleHead ile reddeder: kurcalanmış veri üzerine yeni sürüm kurulamaz.
"""

import json
import os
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
    """Bir kurumun Muninn kopyası + zincirdeki kanıt kaydı."""

    def __init__(self, base: Path | None = None, rpc_url: str | None = None):
        self.base = base or home()
        self.base.mkdir(parents=True, exist_ok=True)
        self.config = json.loads((self.base / "config.json").read_text()) if (self.base / "config.json").exists() else {}
        self.chain = ch.Chain(rpc_url or os.environ.get("KANIT_RPC", self.config.get("rpc", "http://127.0.0.1:8899")))
        self.store = Store(str(self.base / "muninn.db"))

    # ----- kimlikler -----
    def key(self, name: str) -> Keypair:
        return load_keypair(self.base / "keys" / f"{name}.json")

    @property
    def admin(self) -> Keypair:
        return self.key("admin")

    @property
    def org(self) -> Pubkey:
        return ch.org_pda(self.admin.pubkey())

    def experts(self) -> dict[str, str]:
        """İsim → açık anahtar. İsimler zincire çıkmaz, sadece kurumun kendi kaydında durur."""
        return self.config.get("experts", {})

    def name_of(self, pubkey: str) -> str:
        return next((n for n, k in self.experts().items() if k == pubkey), pubkey[:4] + "…" + pubkey[-4:])

    # ----- kurulum -----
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

    # ----- değişiklikler -----
    def _fp(self, d: dict) -> bytes:
        salt = self.store.salt(d["id"])
        return fingerprint(d, salt) if salt else EMPTY

    def create(self, expert: str, node_id: str, text: str) -> tuple[dict, str]:
        with self.store.lock:
            d = self.store.insert_decision(node_id, text, new_salt())
            try:
                sig = self._send(expert, d["id"], ch.CREATE, EMPTY, self._fp(d))
            except Exception:
                self.store.conn.execute("DELETE FROM kanit_salts WHERE decision_id = ?", (d["id"],))
                self.store.conn.execute("DELETE FROM decisions WHERE id = ?", (d["id"],))
                raise
            return d, sig

    def change(self, expert: str, did: str, action: int, **fields) -> tuple[dict, str]:
        """Düzenle / onayla / reddet / taşı: önce zincir, sonra veritabanı."""
        with self.store.lock:
            cur = self.store.get_decision(did)
            if action in STATUS_FOR_ACTION:
                fields["status"] = STATUS_FOR_ACTION[action]
            nxt = {**cur, **fields}
            sig = self._send(expert, did, action, self._fp(cur), fingerprint(nxt, self.store.salt(did)))
            return self.store._set(did, **fields), sig

    def erase(self, expert: str, did: str) -> tuple[dict, str]:
        with self.store.lock:
            cur = self.store.get_decision(did)
            sig = self._send(expert, did, ch.ERASE, self._fp(cur), EMPTY)
            return self.store.erase(did), sig

    def _send(self, expert: str, did: str, action: int, prev: bytes, new: bytes) -> str:
        kp = self.key(expert)
        return self.chain.send([kp], [ch.ix_record_change(kp.pubkey(), self.org, record_id(did), action, prev, new)])

    # ----- doğrulama -----
    def verify(self, did: str) -> dict:
        d = self.store.get_decision(did)
        head = self.chain.record_head(self.org, record_id(did))
        if not head:
            return {"status": "unanchored", "message": "Bu kayıt zincirde hiç yok."}
        base = {"version": head["version"], "last_expert": self.name_of(head["last_expert"]),
                "updated_at": head["updated_at"], "chain_hash": head["head"].hex()}
        if head["last_action"] == ch.ERASE:
            return {**base, "status": "erased", "message": "KVKK ile silindi. Zincirde yalnız silindiği kaydı var."}
        local = self._fp(d)
        if local == head["head"]:
            return {**base, "status": "ok", "local_hash": local.hex(),
                    "message": f"Zincirdeki v{head['version']} ile birebir aynı."}
        return {**base, "status": "tampered", "local_hash": local.hex(),
                "message": "Veritabanındaki içerik zincirdeki onaylı sürümle eşleşmiyor."}

    def history(self, did: str) -> list[dict]:
        events = self.chain.history(self.org, record_id(did))
        for e in events:
            e["expert_name"] = self.name_of(e["expert"])
        return events
