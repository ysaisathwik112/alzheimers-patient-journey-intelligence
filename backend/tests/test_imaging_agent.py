import io
from fastapi.testclient import TestClient
from PIL import Image
from app.main import app
from test_agents import setup

def test_imaging_run_flags_blank_picture_and_claims_no_diagnosis(tmp_path, monkeypatch):
    monkeypatch.setenv("MRI_STORAGE_DIR", str(tmp_path))
    pid, h = setup("imaging1")
    c, base = TestClient(app), f"/api/v1/patients/{pid}"
    buf = io.BytesIO(); Image.new("L", (64, 64), 0).save(buf, "PNG")
    c.post(f"{base}/scans", files={"file": ("a.png", buf.getvalue())}, data={"scan_date": "2024-01-01"}, headers=h)
    out = c.post(f"{base}/agent-runs", json={"operation": "imaging"}, headers=h).json()
    assert out["status"] == "needs_review" and "very low contrast" in out["result"]["scans"][0]["flags"]
    assert "No disease assessment" in out["result"]["disease_assessment"]
    assert "imaging" in [e["agent"] for e in out["events"]]
    assert {f["instrument"] for f in out["result"]["findings"]} == {"MMSE", "IADL"}
