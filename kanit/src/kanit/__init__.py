"""Muninn Proof command line.

  kanit setup [--rpc URL]   organization + expert keys + on-chain registration + demo memory tree
  kanit serve [--port N]    demo UI: http://127.0.0.1:8787
"""

import argparse
from pathlib import Path

ORG_NAME = "Bursa Kalıp A.Ş."
EXPERTS = ["ayse", "mehmet", "can"]


def seed(k) -> None:
    from . import chain as ch

    s = k.store
    if s.nodes():
        return
    root = s.add_node(ORG_NAME, "root")
    kalite = s.add_node("Quality", "area", root["id"])
    uretim = s.add_node("Production", "area", root["id"])
    k12 = s.add_node("Mold K-12", "topic", kalite["id"])
    sertlik = s.add_node("Hardness testing", "topic", kalite["id"])
    vardiya = s.add_node("Shift handover", "topic", uretim["id"])

    d1, _ = k.create("ayse", k12["id"], "Mold K-12 cycle time is 42 s. Above 45 s the risk of flash rises.")
    k.change("mehmet", d1["id"], ch.APPROVE)
    k.create("ayse", k12["id"], "Mold K-12 temperature is kept between 180 and 190 °C.")
    d3, _ = k.create("mehmet", sertlik["id"], "Rockwell hardness: take 3 readings per sample and report the average.")
    k.change("ayse", d3["id"], ch.APPROVE)
    k.create("mehmet", vardiya["id"], "At shift handover, open nonconformities are handed over in the system, not verbally.")


def main() -> None:
    p = argparse.ArgumentParser(prog="kanit")
    sub = p.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("setup")
    st.add_argument("--rpc", default="http://127.0.0.1:8899")
    st.add_argument("--funder", default=str(Path.home() / ".config/solana/id.json"))
    sv = sub.add_parser("serve")
    sv.add_argument("--port", type=int, default=8787)
    a = p.parse_args()

    if a.cmd == "setup":
        from .service import Kanit, load_keypair

        k = Kanit(rpc_url=a.rpc)
        k.setup(ORG_NAME, EXPERTS, load_keypair(Path(a.funder)))
        seed(k)
        print(f"Ready: {ORG_NAME}, organization account {k.org}, {len(k.store.decisions())} records on-chain.")
    else:
        import uvicorn

        uvicorn.run("kanit.web:app", host="127.0.0.1", port=a.port)
