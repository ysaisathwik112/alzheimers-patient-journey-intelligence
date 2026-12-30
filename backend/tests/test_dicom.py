import io
import numpy as np
from fastapi.testclient import TestClient
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, MRImageStorage, generate_uid
from app.main import app
from test_agents import setup

def series(n=12, uid=None):
    uid, out = uid or generate_uid(), []
    for i in range(n):
        meta = FileMetaDataset()
        meta.TransferSyntaxUID, meta.MediaStorageSOPClassUID, meta.MediaStorageSOPInstanceUID = ExplicitVRLittleEndian, MRImageStorage, generate_uid()
        d = FileDataset(None, {}, file_meta=meta, preamble=b"\0" * 128)
        d.SeriesInstanceUID, d.PatientName, d.Rows, d.Columns = uid, "SECRET^NAME", 32, 24
        d.ImageOrientationPatient, d.ImagePositionPatient, d.PixelSpacing = [1, 0, 0, 0, 1, 0], [0, 0, i * 5], [2, 1]
        d.SamplesPerPixel, d.PhotometricInterpretation = 1, "MONOCHROME2"
        d.BitsAllocated, d.BitsStored, d.HighBit, d.PixelRepresentation = 16, 16, 15, 0
        d.PixelData = np.random.default_rng(i).integers(0, 1000, (32, 24), dtype=np.uint16).tobytes()
        buf = io.BytesIO(); d.save_as(buf, enforce_file_format=True); out.append(buf.getvalue())
    return out

def test_dicom_series_converts_without_identifiers(tmp_path, monkeypatch):
    monkeypatch.setenv("MRI_STORAGE_DIR", str(tmp_path))
    pid, h = setup("dcm1")
    c, url = TestClient(app), f"/api/v1/patients/{pid}/scans/dicom"
    send = lambda parts: c.post(url, headers=h, data={"scan_date": "2024-01-01"},
                                files=[("files", (f"{i}.dcm", b)) for i, b in enumerate(parts)])
    good = series()
    assert send(good[:4] + good[5:]).status_code == 422
    assert send(good[:6] + series(6)).status_code == 422
    out = send(list(reversed(good))).json()
    assert out["shape"] == [24, 32, 12] and out["spacing_mm"] == [1, 2, 5] and out["orientation"] == "LPS"
    assert b"SECRET" not in next(tmp_path.iterdir()).read_bytes()
