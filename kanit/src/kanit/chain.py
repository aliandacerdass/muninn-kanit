"""Solana client: muninn_ledger instructions, account reads and event history.

Only `solders` (build and sign transactions) and `httpx` (JSON-RPC) are used.
Instruction layouts match programs/muninn_ledger/tests/test_ledger.rs.
"""

import base64
import re
import struct
import time

import httpx
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.message import MessageV0
from solders.pubkey import Pubkey
from solders.system_program import ID as SYSTEM_PROGRAM
from solders.system_program import TransferParams, transfer
from solders.transaction import VersionedTransaction

from .fingerprint import EMPTY

PROGRAM_ID = Pubkey.from_string("HCRdCRKZBpKG6h47w4UTAaj6hZEJtVtm4q3kbNaA6qo5")

# Anchor discriminators (target/idl/muninn_ledger.json)
DISC = {
    "init_org": bytes([159, 225, 34, 170, 187, 34, 218, 4]),
    "add_expert": bytes([134, 170, 218, 207, 107, 113, 77, 238]),
    "revoke_expert": bytes([68, 53, 236, 154, 159, 133, 167, 138]),
    "reinstate_expert": bytes([135, 231, 11, 216, 24, 196, 165, 131]),
    "record_change": bytes([117, 85, 201, 96, 138, 119, 74, 78]),
}
EVENT_CHANGE = bytes([242, 95, 35, 61, 219, 243, 8, 200])
ACCOUNT_DISC = {
    "RecordHead": bytes([140, 51, 32, 22, 192, 28, 137, 155]),
    "Expert": bytes([40, 65, 45, 195, 171, 5, 209, 184]),
}

ACTIONS = ["create", "edit", "approve", "reject", "move", "erase"]
CREATE, EDIT, APPROVE, REJECT, MOVE, ERASE = range(6)


class ChainError(Exception):
    """The chain rejected a transaction. `code` is the Anchor error name (e.g. StaleHead)."""

    def __init__(self, code: str, logs: list[str] | None = None):
        super().__init__(code)
        self.code = code
        self.logs = logs or []


def _ro(k: Pubkey) -> AccountMeta:
    return AccountMeta(k, False, False)


def _w(k: Pubkey) -> AccountMeta:
    return AccountMeta(k, False, True)


def org_pda(admin: Pubkey) -> Pubkey:
    return Pubkey.find_program_address([b"org", bytes(admin)], PROGRAM_ID)[0]


def expert_pda(org: Pubkey, key: Pubkey) -> Pubkey:
    return Pubkey.find_program_address([b"expert", bytes(org), bytes(key)], PROGRAM_ID)[0]


def record_pda(org: Pubkey, rid: bytes) -> Pubkey:
    return Pubkey.find_program_address([b"record", bytes(org), rid], PROGRAM_ID)[0]


# ---------- instructions ----------

def ix_init_org(admin: Pubkey, name_hash: bytes) -> Instruction:
    return Instruction(PROGRAM_ID, DISC["init_org"] + name_hash,
                       [AccountMeta(admin, True, True), _w(org_pda(admin)), _ro(SYSTEM_PROGRAM)])


def ix_add_expert(admin: Pubkey, key: Pubkey, role: int = 1) -> Instruction:
    org = org_pda(admin)
    return Instruction(PROGRAM_ID, DISC["add_expert"] + bytes(key) + bytes([role]),
                       [AccountMeta(admin, True, True), _w(org), _w(expert_pda(org, key)), _ro(SYSTEM_PROGRAM)])


def ix_revoke_expert(admin: Pubkey, key: Pubkey) -> Instruction:
    org = org_pda(admin)
    return Instruction(PROGRAM_ID, DISC["revoke_expert"],
                       [AccountMeta(admin, True, False), _ro(org), _w(expert_pda(org, key))])


def ix_reinstate_expert(admin: Pubkey, key: Pubkey) -> Instruction:
    org = org_pda(admin)
    return Instruction(PROGRAM_ID, DISC["reinstate_expert"],
                       [AccountMeta(admin, True, False), _ro(org), _w(expert_pda(org, key))])


def ix_record_change(signer: Pubkey, org: Pubkey, rid: bytes, action: int, prev: bytes, new: bytes) -> Instruction:
    data = DISC["record_change"] + rid + bytes([action]) + prev + new
    return Instruction(PROGRAM_ID, data, [
        AccountMeta(signer, True, True), _w(org), _w(expert_pda(org, signer)),
        _w(record_pda(org, rid)), _ro(SYSTEM_PROGRAM),
    ])


def ix_transfer(src: Pubkey, dst: Pubkey, lamports: int) -> Instruction:
    return transfer(TransferParams(from_pubkey=src, to_pubkey=dst, lamports=lamports))


# ---------- RPC ----------

class Chain:
    def __init__(self, rpc_url: str):
        self.url = rpc_url
        self.http = httpx.Client(timeout=30)

    @property
    def cluster(self) -> str:
        return "devnet" if "devnet" in self.url else "local"

    def explorer(self, kind: str, value: str) -> str:
        q = "cluster=devnet" if self.cluster == "devnet" else f"cluster=custom&customUrl={self.url}"
        return f"https://explorer.solana.com/{kind}/{value}?{q}"

    def _rpc(self, method: str, params: list):
        for attempt in range(8):  # public devnet RPC rate-limits (HTTP 429); a resent tx has the same signature
            resp = self.http.post(self.url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
            if resp.status_code != 429 and "Too many requests" not in resp.text:
                break
            time.sleep(1 + attempt)
        r = resp.json()
        if "error" in r:
            err = r["error"]
            logs = (err.get("data") or {}).get("logs") or []
            raise ChainError(_error_code(logs) or err.get("message", "RPC error"), logs)
        return r["result"]

    def send(self, signers: list[Keypair], ixs: list[Instruction]) -> str:
        bh = self._rpc("getLatestBlockhash", [{"commitment": "confirmed"}])["value"]["blockhash"]
        msg = MessageV0.try_compile(signers[0].pubkey(), ixs, [], Hash.from_string(bh))
        tx = VersionedTransaction(msg, signers)
        sig = self._rpc("sendTransaction", [base64.b64encode(bytes(tx)).decode(),
                                            {"encoding": "base64", "preflightCommitment": "confirmed"}])
        for _ in range(80):
            st = self._rpc("getSignatureStatuses", [[sig]])["value"][0]
            if st and st.get("err"):
                raise ChainError("Transaction failed")
            if st and st.get("confirmationStatus") in ("confirmed", "finalized"):
                return sig
            time.sleep(0.4)
        raise ChainError("Confirmation timed out")

    def account(self, addr: Pubkey) -> bytes | None:
        v = self._rpc("getAccountInfo", [str(addr), {"encoding": "base64", "commitment": "confirmed"}])["value"]
        return base64.b64decode(v["data"][0]) if v else None

    def program_account(self, addr: Pubkey, kind: str, min_len: int) -> bytes | None:
        """Account data only if it is owned by muninn_ledger and carries the expected discriminator."""
        v = self._rpc("getAccountInfo", [str(addr), {"encoding": "base64", "commitment": "confirmed"}])["value"]
        if not v or v["owner"] != str(PROGRAM_ID):
            return None
        d = base64.b64decode(v["data"][0])
        return d if len(d) >= min_len and d[:8] == ACCOUNT_DISC[kind] else None

    def balance(self, addr: Pubkey) -> int:
        return self._rpc("getBalance", [str(addr), {"commitment": "confirmed"}])["value"]

    def record_head(self, org: Pubkey, rid: bytes) -> dict | None:
        d = self.program_account(record_pda(org, rid), "RecordHead", 161)
        if not d:
            return None
        version, = struct.unpack_from("<Q", d, 72)
        created, updated = struct.unpack_from("<qq", d, 145)
        return {"version": version, "head": d[80:112], "last_action": d[112],
                "last_expert": str(Pubkey.from_bytes(d[113:145])), "created_at": created, "updated_at": updated}

    def expert_info(self, org: Pubkey, key: Pubkey) -> dict | None:
        d = self.program_account(expert_pda(org, key), "Expert", 98)
        if not d:
            return None
        added, revoked = struct.unpack_from("<qq", d, 74)
        changes, = struct.unpack_from("<Q", d, 90)
        return {"role": d[72], "active": bool(d[73]), "added_at": added, "revoked_at": revoked, "changes": changes}

    def history(self, org: Pubkey, rid: bytes) -> list[dict]:
        """Every signed change of a record, decoded from the event logs of the transactions that touched its account."""
        sigs, before = [], None
        while True:  # page through every signature, 1000 at a time
            opts = {"limit": 1000, "commitment": "confirmed", **({"before": before} if before else {})}
            page = self._rpc("getSignaturesForAddress", [str(record_pda(org, rid)), opts])
            sigs += page
            if len(page) < 1000:
                break
            before = page[-1]["signature"]
        events = []
        for s in sigs:
            if s.get("err"):
                continue
            tx = self._rpc("getTransaction", [s["signature"], {"encoding": "json", "commitment": "confirmed",
                                                               "maxSupportedTransactionVersion": 0}])
            for line in (tx or {}).get("meta", {}).get("logMessages", []) or []:
                if not line.startswith("Program data: "):
                    continue
                raw = base64.b64decode(line[len("Program data: "):])
                if raw[:8] != EVENT_CHANGE or raw[40:72] != rid:
                    continue
                version, = struct.unpack_from("<Q", raw, 72)
                ts, = struct.unpack_from("<q", raw, 177)
                events.append({"version": version, "action": ACTIONS[raw[80]], "prev": raw[81:113].hex(),
                               "new": raw[113:145].hex(), "expert": str(Pubkey.from_bytes(raw[145:177])),
                               "ts": ts, "sig": s["signature"], "explorer": self.explorer("tx", s["signature"])})
        return sorted(events, key=lambda e: e["version"])


def _error_code(logs: list[str]) -> str | None:
    for line in logs:
        m = re.search(r"Error Code: (\w+)", line)
        if m:
            return m.group(1)
    return None


__all__ = ["Chain", "ChainError", "EMPTY", "PROGRAM_ID", "ACTIONS"]
