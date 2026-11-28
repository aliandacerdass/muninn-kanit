"""End to end: needs a local Solana (Surfpool) with muninn_ledger deployed.
Run: surfpool start -n devnet --ci  and  solana program deploy ... --url http://127.0.0.1:8899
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


pytestmark = pytest.mark.skipif(not _program_deployed(), reason="no local Solana or program not deployed")


@pytest.fixture()
def k(tmp_path):
    kn = Kanit(base=tmp_path, rpc_url=RPC)
    kn.setup("Test Molds Ltd.", ["ayse", "mehmet"], load_keypair(Path.home() / ".config/solana/id.json"))
    return kn


def test_create_edit_approve_is_verified_with_who_and_version(k):
    root = k.store.add_node("Kalite", "area")
    d, _ = k.create("ayse", root["id"], "Mold K-12 cycle time 42 s")
    assert k.verify(d["id"])["status"] == "ok"
    k.change("ayse", d["id"], ch.EDIT, text="Mold K-12 cycle time 44 s")
    k.change("mehmet", d["id"], ch.APPROVE)

    v = k.verify(d["id"])
    assert (v["status"], v["version"], v["last_expert"]) == ("ok", 3, "mehmet")
    hist = k.history(d["id"])
    assert [(e["version"], e["action"], e["expert_name"]) for e in hist] == [
        (1, "create", "ayse"), (2, "edit", "ayse"), (3, "approve", "mehmet")]
    assert hist[1]["prev"] == hist[0]["new"]


def test_secret_db_edit_is_detected_and_chain_refuses_to_build_on_it(k):
    root = k.store.add_node("Kalite", "area")
    d, _ = k.create("ayse", root["id"], "Torque 35 Nm")
    k.store.raw_update_text(d["id"], "Torque 25 Nm")  # attacker
    assert k.verify(d["id"])["status"] == "tampered"
    with pytest.raises(ch.ChainError) as e:
        k.change("ayse", d["id"], ch.APPROVE)
    assert e.value.code == "StaleHead"
    assert k.store.get_decision(d["id"])["status"] == "candidate"  # rejected on-chain, DB unchanged


def test_revoked_expert_is_refused(k):
    root = k.store.add_node("Kalite", "area")
    d, _ = k.create("mehmet", root["id"], "Hardness 58 HRC")
    k.revoke("mehmet")
    with pytest.raises(ch.ChainError) as e:
        k.change("mehmet", d["id"], ch.EDIT, text="Hardness 50 HRC")
    assert e.value.code == "ExpertInactive"
    assert k.store.get_decision(d["id"])["text"] == "Hardness 58 HRC"
    k.reinstate("mehmet")  # authorization given back: the same key can write again
    k.change("mehmet", d["id"], ch.EDIT, text="Hardness 60 HRC")
    assert k.verify(d["id"])["status"] == "ok"


def test_kvkk_erase_removes_content_and_salt_and_freezes_record(k):
    root = k.store.add_node("Kalite", "area")
    d, _ = k.create("ayse", root["id"], "Operator shift note")
    k.erase("ayse", d["id"])
    assert k.store.get_decision(d["id"])["text"] == ""
    assert k.store.salt(d["id"]) is None
    assert k.verify(d["id"])["status"] == "erased"
    with pytest.raises(ch.ChainError) as e:
        k.change("ayse", d["id"], ch.EDIT, text="Operator shift note")
    assert e.value.code == "RecordErased"
