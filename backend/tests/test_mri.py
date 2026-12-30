import gzip
from datetime import date
import nibabel as nib
import numpy as np
from fastapi.testclient import TestClient
from app.main import app
from test_agents import setup

def volume(shape):
    data = np.random.default_rng(0).random(shape).astype(np.float32)
    return gzip.compress(nib.Nifti1Image(data, np.diag([1, 1, 2, 1])).to_bytes())

def test_scan_upload_checks_and_isolation(tmp_path, monkeypatch):
    monkeypatch.setenv("MRI_STORAGE_DIR", str(tmp_path))
    pid, h = setup("mri1")
    _, other = setup("mri2")
    c, url = TestClient(app), f"/api/v1/patients/{pid}/scans"
    send = lambda b, hd=h: c.post(url, files={"file": ("a.nii.gz", b)}, data={"scan_date": "2024-01-01"}, headers=hd)
    assert send(b"not a scan").status_code == 422
    assert send(volume((32, 32))).status_code == 422
    good = volume((32, 40, 20))
    assert send(good, other).status_code == 404
    out = send(good).json()
    assert out["spacing_mm"] == [1, 1, 2] and out["orientation"] == "RAS"
    assert send(good).status_code == 409
    assert set(c.get(f"{url}/{out['id']}/preview", headers=h).json()) == {"sagittal", "coronal", "axial"}
    assert c.get(f"{url}/{out['id']}/preview", headers=other).status_code == 404
