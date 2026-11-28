from kanit.ask import rank, split

NODES = [
    {"id": "root", "parent_id": None, "title": "Bursa Kalıp A.Ş."},
    {"id": "q", "parent_id": "root", "title": "Quality"},
    {"id": "k12", "parent_id": "q", "title": "Mold K-12"},
    {"id": "mat", "parent_id": "root", "title": "Materials"},
]
DECISIONS = [
    {"id": "a", "node_id": "k12", "text": "Mold K-12 cycle time is 42 s.", "status": "approved", "updated_at": "1"},
    {"id": "b", "node_id": "k12", "text": "Mold K-12 cycle time is 52 s.", "status": "approved", "updated_at": "2"},
    {"id": "c", "node_id": "mat", "text": "Dry PA66 granules at 80 °C for 4 hours.", "status": "approved", "updated_at": "3"},
    {"id": "d", "node_id": "k12", "text": "", "status": "erased", "updated_at": "4"},
]


def test_rank_finds_the_matching_records_and_skips_erased_ones():
    ids = [d["id"] for d in rank("What is the cycle time of Mold K-12?", DECISIONS, NODES)]
    assert set(ids) == {"a", "b"}
    assert rank("How long do we dry PA66?", DECISIONS, NODES)[0]["id"] == "c"
    assert rank("Mold K-12", DECISIONS, NODES)[0]["path"] == "Quality › Mold K-12"


def test_tampered_records_are_excluded_from_the_answer():
    verify = lambda did: {"status": "tampered" if did == "b" else "ok", "version": 2}  # noqa: E731
    trusted, excluded = split(rank("cycle time Mold K-12", DECISIONS, NODES), verify)
    assert [d["id"] for d in trusted] == ["a"]
    assert [d["id"] for d in excluded] == ["b"]
