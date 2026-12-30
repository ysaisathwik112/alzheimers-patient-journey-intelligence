from fastapi.testclient import TestClient
from app.library import chunks
from app.main import app
from app.models import Clinician, Session
from app.security import read_token
from test_agents import setup

def test_chunks_cover_every_line():
    parts = list(chunks("\n".join(f"l{i}" for i in range(1, 12))))
    assert [(p["first_line"], p["last_line"]) for p in parts] == [(1, 5), (5, 9), (9, 11)]

def test_only_clinicians_add_and_results_cite():
    _, h = setup("lib1")
    c = TestClient(app)
    form = {"title": "Test note", "reference": "made-up reference", "permission": "own text"}
    add = lambda: c.post("/api/v1/library", data=form, files={"file": ("g.txt", b"Zebrafinch guidance.")}, headers=h)
    assert add().status_code == 403
    with Session() as s:
        s.add(Clinician(user_id=read_token(h["Authorization"].split()[1]))); s.commit()
    assert add().status_code == 201 and add().status_code == 409
    hit = c.get("/api/v1/library/search?q=zebrafinch", headers=h).json()["results"][0]
    assert (hit["title"], hit["first_line"]) == ("Test note", 1)
    assert c.get("/api/v1/library/search?q=zebrafinch").status_code == 401
