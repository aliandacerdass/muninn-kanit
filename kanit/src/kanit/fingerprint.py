"""Parmak izi: bir hafıza kaydının içeriğini zincire çıkarmadan temsil eden 32 baytlık özet.

fingerprint = sha256(tuz ‖ kanonik_json{id, node_id, text, status})

- Tuz kayıt başına rastgeledir ve sadece cihazda durur. Tuzu bilmeyen, kısa bir metni
  tahmin ederek parmak izini eşleştiremez (sözlük saldırısına karşı).
- KVKK silmesinde tuz silinir: zincirdeki parmak izi artık hiçbir içerikle bağlanamaz.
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
    """Muninn kayıt kimliği zincire ham haliyle değil, özet olarak gider."""
    return hashlib.sha256(b"muninn-record:" + decision_id.encode()).digest()


def name_hash(name: str) -> bytes:
    return hashlib.sha256(name.encode()).digest()
