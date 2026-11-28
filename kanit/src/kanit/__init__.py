"""Muninn Kanıt komut satırı.

  kanit setup [--rpc URL]   kurum + uzman anahtarları + zincir kaydı + demo hafıza ağacı
  kanit serve [--port N]    demo ekranı: http://127.0.0.1:8787
"""

import argparse
from pathlib import Path

ORG_NAME = "Bursa Kalıp A.Ş."
EXPERTS = ["ayse", "mehmet"]


def seed(k) -> None:
    from . import chain as ch

    s = k.store
    if s.nodes():
        return
    root = s.add_node(ORG_NAME, "root")
    kalite = s.add_node("Kalite", "area", root["id"])
    uretim = s.add_node("Üretim", "area", root["id"])
    k12 = s.add_node("Kalıp K-12", "topic", kalite["id"])
    sertlik = s.add_node("Sertlik ölçümü", "topic", kalite["id"])
    vardiya = s.add_node("Vardiya devri", "topic", uretim["id"])

    d1, _ = k.create("ayse", k12["id"], "K-12 kalıbında çevrim süresi 42 sn. 45 sn'yi aşarsa çapak riski artar.")
    k.change("mehmet", d1["id"], ch.APPROVE)
    k.create("ayse", k12["id"], "K-12 için kalıp sıcaklığı 180-190 °C aralığında tutulur.")
    d3, _ = k.create("mehmet", sertlik["id"], "Rockwell ölçümünde numune başına 3 okuma alınır, ortalaması raporlanır.")
    k.change("ayse", d3["id"], ch.APPROVE)
    k.create("mehmet", vardiya["id"], "Vardiya devrinde açık uygunsuzluklar sözlü değil, sistem üzerinden devredilir.")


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
        print(f"Hazır: {ORG_NAME}, kurum hesabı {k.org}, {len(k.store.decisions())} kayıt zincirde.")
    else:
        import uvicorn

        uvicorn.run("kanit.web:app", host="127.0.0.1", port=a.port)
