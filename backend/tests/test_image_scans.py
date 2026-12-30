import io
from fastapi.testclient import TestClient
from PIL import Image
from app.main import app
from test_agents import setup

def test_jpg_png_pdf_scans(tmp_path, monkeypatch):
    monkeypatch.setenv("MRI_STORAGE_DIR", str(tmp_path))
    pid, h = setup("img1")
    c, url = TestClient(app), f"/api/v1/patients/{pid}/scans"
    send = lambda b: c.post(url, files={"file": ("x", b)}, data={"scan_date": "2024-01-01"}, headers=h)
    for fmt in ("JPEG", "PNG", "PDF"):
        buf = io.BytesIO(); Image.new("L", (64, 48), 90).save(buf, fmt)
        out = send(buf.getvalue())
        assert out.status_code == 201 and out.json()["orientation"] == "2D", fmt
        assert "image 1" in c.get(f"{url}/{out.json()['id']}/preview", headers=h).json()
    assert send(b"\x89PNG broken").status_code == 422

def test_imaging_run_reports_quality_without_diagnosis(tmp_path, monkeypatch):
    monkeypatch.setenv("MRI_STORAGE_DIR", str(tmp_path))
    pid, h = setup("img2")
    c = TestClient(app)
    buf = io.BytesIO(); Image.new("L", (64, 48), 90).save(buf, "PNG")
    c.post(f"/api/v1/patients/{pid}/scans", files={"file": ("x.png", buf.getvalue())}, data={"scan_date": "2024-01-01"}, headers=h)
    out = c.post(f"/api/v1/patients/{pid}/agent-runs", json={"operation": "imaging"}, headers=h).json()
    assert "very low contrast" in out["result"]["scans"][0]["flags"]
    assert "No disease assessment" in out["result"]["disease_assessment"]
