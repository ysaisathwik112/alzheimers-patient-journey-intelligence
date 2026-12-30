from fastapi.testclient import TestClient
from app.history import seed_history
from app.main import app
from app.models import Clinician, Session
from app.security import read_token
from test_agents import setup

def test_history_is_validated_scoped_and_backfilled_once():
    pid, h = setup("hist1")
    _, other = setup("hist2")
    c, base = TestClient(app), f"/api/v1/patients/{pid}"
    visit = {"on": "2024-01-01", "note": "Review visit"}
    assert c.post(f"{base}/visits", json=visit, headers=h).status_code == 403
    with Session() as s:
        s.add(Clinician(user_id=read_token(h["Authorization"].split()[1]))); s.commit()
        assert seed_history(s) > 0
        s.commit()
        assert seed_history(s) == 0
    assert c.post(f"{base}/visits", json=visit, headers=h).status_code == 201
    bad = {"name": "donepezil", "start": "2024-01-02", "end": "2024-01-01"}
    assert c.post(f"{base}/medications", json=bad, headers=h).status_code == 422
    dates = [e["date"] for e in c.get(f"{base}/history", headers=h).json()]
    assert dates == sorted(dates) and "2024-01-01" in dates
    assert c.get(f"{base}/history", headers=other).status_code == 404
