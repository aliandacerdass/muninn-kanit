"""Uçtan uca: yerel Solana (Surfpool) + yüklü muninn_ledger programı gerekir.
Çalıştırma: surfpool start -n devnet --ci  ve  solana program deploy ... --url http://127.0.0.1:8899
"""
import os
from pathlib import Path

import httpx
import pytest

from kanit import chain as ch
from kanit.service import Kanit, load_keypair

RPC = os.environ.get("KANIT_TEST_RPC", "http://127.0.0.1:8899")


def _program_deployed() -> bool:
    try:
        r = httpx.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": "getAccountInfo",
                                  "params": [str(ch.PROGRAM_ID), {"encoding": "base64"}]}, timeout=3).json()
        return bool(r["result"]["value"])
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _program_deployed(), reason="yerel Solana ya da program yok")


@pytest.fixture()
def k(tmp_path):
    kn = Kanit(base=tmp_path, rpc_url=RPC)
    kn.setup("Test Kalıp A.Ş.", ["ayse", "mehmet"], load_keypair(Path.home() / ".config/solana/id.json"))
    return kn


def test_create_edit_approve_is_verified_with_who_and_version(k):
    root = k.store.add_node("Kalite", "area")
    d, _ = k.create("ayse", root["id"], "K-12 kalıbı çevrim süresi 42 sn")
    assert k.verify(d["id"])["status"] == "ok"
    k.change("ayse", d["id"], ch.EDIT, text="K-12 kalıbı çevrim süresi 44 sn")
    k.change("mehmet", d["id"], ch.APPROVE)

    v = k.verify(d["id"])
    assert (v["status"], v["version"], v["last_expert"]) == ("ok", 3, "mehmet")
    hist = k.history(d["id"])
    assert [(e["version"], e["action"], e["expert_name"]) for e in hist] == [
        (1, "create", "ayse"), (2, "edit", "ayse"), (3, "approve", "mehmet")]
    assert hist[1]["prev"] == hist[0]["new"]


def test_secret_db_edit_is_detected_and_chain_refuses_to_build_on_it(k):
    root = k.store.add_node("Kalite", "area")
    d, _ = k.create("ayse", root["id"], "Tork değeri 35 Nm")
    k.store.raw_update_text(d["id"], "Tork değeri 25 Nm")  # saldırgan
    assert k.verify(d["id"])["status"] == "tampered"
    with pytest.raises(ch.ChainError) as e:
        k.change("ayse", d["id"], ch.APPROVE)
    assert e.value.code == "StaleHead"
    assert k.store.get_decision(d["id"])["status"] == "candidate"  # zincir reddetti, DB değişmedi


def test_revoked_expert_is_refused(k):
    root = k.store.add_node("Kalite", "area")
    d, _ = k.create("mehmet", root["id"], "Sertlik 58 HRC")
    k.revoke("mehmet")
    with pytest.raises(ch.ChainError) as e:
        k.change("mehmet", d["id"], ch.EDIT, text="Sertlik 50 HRC")
    assert e.value.code == "ExpertInactive"
    assert k.store.get_decision(d["id"])["text"] == "Sertlik 58 HRC"


def test_kvkk_erase_removes_content_and_salt_and_freezes_record(k):
    root = k.store.add_node("Kalite", "area")
    d, _ = k.create("ayse", root["id"], "Operatör Ali Y. vardiya notu")
    k.erase("ayse", d["id"])
    assert k.store.get_decision(d["id"])["text"] == ""
    assert k.store.salt(d["id"]) is None
    assert k.verify(d["id"])["status"] == "erased"
