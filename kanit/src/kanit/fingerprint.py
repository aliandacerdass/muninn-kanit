"""Fingerprint: a 32-byte digest that stands for a memory record without putting its content on-chain.

fingerprint = sha256(salt ‖ canonical_json{id, node_id, status, text})

- The salt is random per record and stays on the device. Without it, nobody can match a
  fingerprint by guessing a short text (dictionary attack).
- A GDPR/KVKK erasure deletes the salt: the on-chain fingerprint can no longer be linked to any content.
"""

import hashlib
import json
import os

EMPTY = bytes(32)


def new_salt() -> bytes:
    return os.urandom(32)


def canonical(record: dict) -> bytes:
    body = {k: record[k] for k in ("id", "node_id", "text", "status")}
    return json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def fingerprint(record: dict, salt: bytes) -> bytes:
    return hashlib.sha256(salt + canonical(record)).digest()


def record_id(decision_id: str) -> bytes:
    """The Muninn record id goes on-chain only as a digest, never raw."""
    return hashlib.sha256(b"muninn-record:" + decision_id.encode()).digest()


def name_hash(name: str) -> bytes:
    return hashlib.sha256(name.encode()).digest()
