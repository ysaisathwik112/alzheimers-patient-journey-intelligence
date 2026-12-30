from datetime import date
from fastapi.testclient import TestClient
from app import agents
from app.main import app
from app.models import Assessment, Patient, Permission, Session, User
from app.security import hash_password, make_token

def setup(name):
    with Session() as s:
        u = User(username=name, password_hash=hash_password("pw"))
        p = Patient(code=name, birth_date=date(1940, 1, 1))
        s.add_all([u, p]); s.flush()
        s.add(Permission(user_id=u.id, patient_id=p.id))
        for inst, ver, a, b in [("MMSE", "standard", 28, 22), ("IADL", "Lawton", 8, 5)]:
            for day, score in [(date(2020, 1, 1), a), (date(2022, 1, 1), b)]:
                s.add(Assessment(patient_id=p.id, instrument=inst, version=ver, score=score,
                                 administered=day, source="test"))
        s.commit()
        return p.id, {"Authorization": f"Bearer {make_token(u.id)}"}

def test_run_is_logged_and_isolated():
    pid, h = setup("agent1")
    _, other = setup("agent2")
    c = TestClient(app)
    url = f"/api/v1/patients/{pid}/agent-runs"
    assert c.post(url, json={"operation": "summary"}, headers=other).status_code == 404
    out = c.post(url, json={"operation": "summary"}, headers=h).json()
    assert out["status"] == "completed"
    assert {e["agent"] for e in out["events"]} == {"supervisor", "timeline", "cognitive", "functional"}
    assert {f["instrument"] for f in out["result"]["findings"]} == {"MMSE", "IADL"}
    assert c.get(f"/api/v1/agent-runs/{out['run_id']}", headers=h).status_code == 200
    assert c.get(f"/api/v1/agent-runs/{out['run_id']}", headers=other).status_code == 404

def test_plan_selects_agents():
    pid, _ = setup("agent3")
    assert [e["agent"] for e in agents.run_workflow(pid, "functional")["events"]] == ["supervisor", "timeline", "functional"]

def test_failure_is_bounded(monkeypatch):
    def boom(_): raise OSError("db down")
    monkeypatch.setattr(agents, "load_analysis", boom)
    out = agents.run_workflow(1, "summary")
    assert out["status"] == "failed" and out["result"]["findings"] == []
    assert out["events"][-1]["attempts"] == 2
