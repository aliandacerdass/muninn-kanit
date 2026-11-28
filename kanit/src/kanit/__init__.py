"""Muninn Proof command line.

  kanit setup [--rpc URL]   organization + expert keys + on-chain registration + demo memory tree
  kanit seed                add any missing demo records (idempotent; every record is signed on-chain)
  kanit serve [--port N]    demo UI: http://127.0.0.1:8787
"""

import argparse
from pathlib import Path

ORG_NAME = "Bursa Kalıp A.Ş."
EXPERTS = ["ayse", "mehmet", "can"]

# Demo memory tree: (area, topic, author, text, approver or None). Fictional data. Kept in sync with static/mock.js.
SEED = [
    ("Quality", "Mold K-12", "ayse", "Mold K-12 cycle time is 42 s. Above 45 s the risk of flash rises.", "mehmet"),
    ("Quality", "Mold K-12", "ayse", "Mold K-12 temperature is kept between 180 and 190 °C.", None),
    ("Quality", "Mold K-12", "mehmet", "Mold K-12 cooling time never goes below 8 s.", "ayse"),
    ("Quality", "Hardness testing", "mehmet", "Rockwell hardness: take 3 readings per sample and report the average.", "ayse"),
    ("Quality", "Hardness testing", "ayse", "Hardness target for part B-7 is 58 to 62 HRC.", "mehmet"),
    ("Quality", "Visual inspection", "ayse", "Flash longer than 0.3 mm on the parting line is a reject.", "mehmet"),
    ("Quality", "Visual inspection", "mehmet", "Check the first 5 parts of every shift under the inspection lamp.", None),
    ("Production", "Shift handover", "mehmet", "At shift handover, open nonconformities are handed over in the system, not verbally.", None),
    ("Production", "Shift handover", "ayse", "Scrap counts are entered before the shift ends.", "mehmet"),
    ("Production", "Press P-3", "ayse", "Press P-3 holding pressure is 650 bar for PA66 parts.", "mehmet"),
    ("Materials", "Raw material", "mehmet", "Dry PA66 granules at 80 °C for 4 hours before use.", "ayse"),
    ("Materials", "Raw material", "ayse", "Recycled material share stays below 20%.", None),
    ("Maintenance", "Preventive maintenance", "mehmet", "Mold K-12 ejector pins are checked every 50,000 cycles.", "ayse"),
]


def seed(k) -> int:
    """Create the demo tree; records that already exist (same branch, same text) are skipped."""
    from . import chain as ch

    s = k.store

    def node(title: str, kind: str, parent: dict | None) -> dict:
        pid = parent["id"] if parent else None
        for n in s.nodes():
            if n["title"] == title and n["parent_id"] == pid:
                return n
        return s.add_node(title, kind, pid)

    root, added = node(ORG_NAME, "root", None), 0
    for area, topic, author, text, approver in SEED:
        t = node(topic, "topic", node(area, "area", root))
        if any(d["node_id"] == t["id"] and d["text"] == text for d in s.decisions()):
            continue
        d, _ = k.create(author, t["id"], text)
        if approver:
            k.change(approver, d["id"], ch.APPROVE)
        added += 1
    return added


def main() -> None:
    p = argparse.ArgumentParser(prog="kanit")
    sub = p.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("setup")
    st.add_argument("--rpc", default="http://127.0.0.1:8899")
    st.add_argument("--funder", default=str(Path.home() / ".config/solana/id.json"))
    sub.add_parser("seed")
    sv = sub.add_parser("serve")
    sv.add_argument("--port", type=int, default=8787)
    a = p.parse_args()

    if a.cmd == "setup":
        from .service import Kanit, load_keypair

        k = Kanit(rpc_url=a.rpc)
        k.setup(ORG_NAME, EXPERTS, load_keypair(Path(a.funder)))
        seed(k)
        print(f"Ready: {ORG_NAME}, organization account {k.org}, {len(k.store.decisions())} records on-chain.")
    elif a.cmd == "seed":
        from .service import Kanit

        k = Kanit()
        print(f"Added {seed(k)} records; {len(k.store.decisions())} in total.")
    else:
        import uvicorn

        uvicorn.run("kanit.web:app", host="127.0.0.1", port=a.port)
