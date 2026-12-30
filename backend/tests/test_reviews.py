from datetime import date
from fastapi.testclient import TestClient
from app.main import app
from app.models import Assessment, Clinician, Session
from test_agents import setup

def test_review_resolves_conflict_without_editing_original():
    pid, h = setup("rev1")
    other_pid, _ = setup("rev2")
    with Session() as s:
        bad = Assessment(patient_id=pid, instrument="MMSE", version="standard", score=10,
                         administered=date(2022, 1, 1), source="test")
        s.add(bad); s.commit()
        aid = bad.id
    c = TestClient(app)
    base = f"/api/v1/patients/{pid}"
    url = f"{base}/assessments/{aid}/reviews"
    body = {"decision": "reject", "reason": "transcription error"}
    assert [w["type"] for w in c.get(f"{base}/journey", headers=h).json()["warnings"]] == ["conflicting_scores"]
    assert c.post(url, json=body, headers=h).status_code == 403
    with Session() as s:
        from app.security import read_token
        s.add(Clinician(user_id=read_token(h["Authorization"].split()[1]))); s.commit()
    assert c.post(f"/api/v1/patients/{other_pid}/assessments/{aid}/reviews", json=body, headers=h).status_code == 404
    assert c.post(url, json=body, headers=h).status_code == 201
    out = c.get(f"{base}/journey", headers=h).json()
    assert out["warnings"] == []
    assert next(x for x in out["changes"] if x["instrument"] == "MMSE")["delta"] == -6
    assert next(e for e in out["events"] if e["record_id"] == aid)["status"] == "rejected"
    assert len(c.get(url, headers=h).json()) == 1
    with Session() as s:
        row = s.get(Assessment, aid)
        assert (row.score, row.status) == (10, "unverified")
