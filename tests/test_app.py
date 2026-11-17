"""Fast tests: audit hash chain and the decision rule. Run: pytest -q tests"""
import importlib

import pytest


@pytest.fixture()
def dbmod(tmp_path, monkeypatch):
    monkeypatch.setenv("KHATM_DATA", str(tmp_path))
    from app import config, db
    importlib.reload(config)
    importlib.reload(db)
    db.init()
    return db


def test_audit_chain_detects_tampering(dbmod):
    with dbmod.session() as con:
        dbmod.audit(con, "verifier:1", "enroll", "KH-0001", {"references": 6})
        dbmod.audit(con, "buyer", "verify", "KH-0001", {"result": "match"})
        assert dbmod.verify_chain(con) == {"ok": True, "records": 2, "head": con.execute(
            "SELECT record_hash FROM audit_logs ORDER BY id DESC LIMIT 1").fetchone()[0]}
        con.execute("UPDATE audit_logs SET details_json = ? WHERE id = 1", ('{"references": 1}',))
        assert dbmod.verify_chain(con) == {"ok": False, "broken_at": 1, "records": 2}


def test_decision_rule():
    from app import vision
    D = vision.Decision
    assert vision.decide(D(101, .5, 1, 1, None, coverage=0.46)) == "match"
    # many matches but squeezed into a strip (repeating comb teeth): never a match
    assert vision.decide(D(25, .3, 1, 1, None, coverage=0.14)) == "retake"
    assert vision.decide(D(14, .3, 1, 1, None, coverage=0.1)) == "mismatch"
