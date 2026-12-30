import io
from docx import Document as Docx
from fastapi.testclient import TestClient
from app.documents import extract, read_text
from app.main import app
from app.models import Clinician, Session
from app.security import read_token
from test_agents import setup

def test_extraction_does_not_guess():
    facts, skipped = extract("2024-01-05 MMSE: 22/30\nMoCA: 20 on 2024-01-05\n2024-01-05 MoCA: 20\n2024-13-01 MMSE: 3")
    assert [(f["instrument"], f["score"], f["line"]) for f in facts] == [("MMSE", 22.0, 1)]
    assert skipped == [2, 3, 4]

def test_docx():
    d, buf = Docx(), io.BytesIO()
    d.add_paragraph("2024-01-05 Lawton IADL: 6"); d.save(buf)
    assert extract(read_text("a.docx", buf.getvalue()))[0][0]["instrument"] == "IADL"

def test_upload_then_clinician_accepts():
    pid, h = setup("doc1")
    c = TestClient(app)
    base = f"/api/v1/patients/{pid}"
    file = {"file": ("n.txt", b"2023-05-01 MMSE: 25", "text/plain")}
    assert c.post(f"{base}/documents", files=file, headers=h).json()["proposed"] == 1
    assert c.post(f"{base}/documents", files=file, headers=h).status_code == 409
    fid = c.get(f"{base}/facts", headers=h).json()[0]["id"]
    before = len(c.get(f"{base}/journey", headers=h).json()["events"])
    url, body = f"{base}/facts/{fid}", {"decision": "accept"}
    assert c.post(url, json=body, headers=h).status_code == 403
    with Session() as s:
        s.add(Clinician(user_id=read_token(h["Authorization"].split()[1]))); s.commit()
    assert c.post(url, json=body, headers=h).status_code == 200
    assert c.post(url, json=body, headers=h).status_code == 409
    assert len(c.get(f"{base}/journey", headers=h).json()["events"]) == before + 1

def test_caution_flags_without_removing():
    from app.documents import caution
    line = "2024-01-05 Mother's MMSE: 12"
    assert caution(line) and extract(line)[0] and caution("2024-01-05 MMSE: 22") is None

def test_day_month_year_dates_are_read():
    assert extract("05-03-2026 MMSE: 22")[0][0]["administered"].isoformat() == "2026-03-05"
