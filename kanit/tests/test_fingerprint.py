from kanit.fingerprint import canonical, fingerprint, record_id

REC = {"id": "a", "node_id": "n", "text": "Çevrim süresi 42 sn", "status": "candidate", "created_at": "x"}


def test_fingerprint_is_stable_and_ignores_non_content_fields():
    salt = b"s" * 32
    assert fingerprint(REC, salt) == fingerprint({**REC, "created_at": "y"}, salt)


def test_any_content_change_changes_fingerprint():
    salt = b"s" * 32
    base = fingerprint(REC, salt)
    for k, v in [("text", "Çevrim süresi 45 sn"), ("status", "approved"), ("node_id", "m")]:
        assert fingerprint({**REC, k: v}, salt) != base


def test_salt_hides_content_from_guessing():
    assert fingerprint(REC, b"a" * 32) != fingerprint(REC, b"b" * 32)


def test_canonical_keeps_non_ascii_text_and_record_id_hides_raw_id():
    assert "Çevrim".encode() in canonical(REC)
    assert len(record_id("a")) == 32 and record_id("a") != record_id("b")
