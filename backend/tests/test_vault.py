from cryptography.fernet import Fernet
from app import vault

def test_files_are_encrypted_when_key_set(tmp_path, monkeypatch):
    monkeypatch.setenv("STORAGE_KEY", Fernet.generate_key().decode())
    vault.save(tmp_path / "a", b"scan-bytes")
    assert b"scan-bytes" not in (tmp_path / "a").read_bytes()
    assert vault.load(tmp_path / "a") == b"scan-bytes"

def test_analysis_reads_encrypted_scans(tmp_path, monkeypatch):
    import io
    from fastapi.testclient import TestClient
    from PIL import Image
    from app.main import app
    from test_agents import setup
    monkeypatch.setenv("MRI_STORAGE_DIR", str(tmp_path))
    monkeypatch.setenv("STORAGE_KEY", Fernet.generate_key().decode())
    pid, h = setup("vault1")
    c, buf = TestClient(app), io.BytesIO()
    Image.effect_noise((300, 300), 60).save(buf, "PNG")
    base = f"/api/v1/patients/{pid}"
    assert c.post(f"{base}/scans", files={"file": ("a.png", buf.getvalue())}, data={"scan_date": "2022-01-01"}, headers=h).status_code == 201
    out = c.post(f"{base}/agent-runs", json={"operation": "imaging"}, headers=h).json()
    assert out["status"] != "failed", out
