"""Muninn hafıza ağacının küçük kopyası (Muninn-Core motor/src/muninn/db.py şemasının alt kümesi).

Dallar (nodes) ve içlerindeki hafıza kayıtları (decisions). Kanıt için tek ek: kayıt başına tuz.
Muninn-Core'da olduğu gibi her kayıt yazımı tek noktadan (`_set`) geçer.
"""

import sqlite3
import threading
import uuid
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS nodes (
    id TEXT PRIMARY KEY,
    parent_id TEXT REFERENCES nodes(id),
    title TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('root', 'area', 'topic', 'project')),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS decisions (
    id TEXT PRIMARY KEY,
    node_id TEXT NOT NULL REFERENCES nodes(id),
    text TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('candidate', 'approved', 'rejected', 'erased')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS kanit_salts (
    decision_id TEXT PRIMARY KEY REFERENCES decisions(id),
    salt BLOB NOT NULL
);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: str):
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.lock = threading.RLock()

    # ----- dallar -----
    def add_node(self, title: str, kind: str, parent_id: str | None = None) -> dict:
        nid = str(uuid.uuid4())
        self.conn.execute("INSERT INTO nodes VALUES (?,?,?,?,?)", (nid, parent_id, title, kind, now()))
        return self.get_node(nid)

    def get_node(self, nid: str) -> dict:
        row = self.conn.execute("SELECT * FROM nodes WHERE id = ?", (nid,)).fetchone()
        if not row:
            raise KeyError("Dal bulunamadı")
        return dict(row)

    def nodes(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM nodes ORDER BY created_at, title")]

    # ----- kayıtlar -----
    def insert_decision(self, node_id: str, text: str, salt: bytes) -> dict:
        self.get_node(node_id)
        did, t = str(uuid.uuid4()), now()
        self.conn.execute("INSERT INTO decisions VALUES (?,?,?,?,?,?)", (did, node_id, text, "candidate", t, t))
        self.conn.execute("INSERT INTO kanit_salts VALUES (?,?)", (did, salt))
        return self.get_decision(did)

    def get_decision(self, did: str) -> dict:
        row = self.conn.execute("SELECT * FROM decisions WHERE id = ?", (did,)).fetchone()
        if not row:
            raise KeyError("Kayıt bulunamadı")
        return dict(row)

    def decisions(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM decisions ORDER BY created_at")]

    def salt(self, did: str) -> bytes | None:
        row = self.conn.execute("SELECT salt FROM kanit_salts WHERE decision_id = ?", (did,)).fetchone()
        return bytes(row["salt"]) if row else None

    def _set(self, did: str, **fields) -> dict:
        fields["updated_at"] = now()
        cols = ", ".join(f"{k} = ?" for k in fields)
        self.conn.execute(f"UPDATE decisions SET {cols} WHERE id = ?", (*fields.values(), did))
        return self.get_decision(did)

    def erase(self, did: str) -> dict:
        """KVKK silmesi: içerik boşaltılır, tuz silinir; satır mezar taşı olarak kalır."""
        self.conn.execute("DELETE FROM kanit_salts WHERE decision_id = ?", (did,))
        return self._set(did, text="", status="erased")

    def raw_update_text(self, did: str, text: str) -> None:
        """Demo için 'saldırgan': uygulamayı atlayıp veritabanını doğrudan değiştirir."""
        self.conn.execute("UPDATE decisions SET text = ? WHERE id = ?", (text, did))
