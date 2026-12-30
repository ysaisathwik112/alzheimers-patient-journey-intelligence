from fastapi.testclient import TestClient
from app.main import app
from test_agents import setup

def test_dashboard_and_report_are_scoped():
    pid, h = setup("over1")
    other_pid, other = setup("over2")
    c = TestClient(app)
    d = c.get("/api/v1/dashboard", headers=h).json()
    assert (d["patients"], d["assessments"], d["patients_needing_review"]) == (1, 4, 0)
    out = c.get(f"/api/v1/patients/{pid}/report", headers=h).json()
    assert "MMSE standard: worsened (-6" in out["markdown"] and "must not be used as a diagnosis" in out["markdown"]
    assert c.get(f"/api/v1/patients/{other_pid}/report", headers=h).status_code == 404
