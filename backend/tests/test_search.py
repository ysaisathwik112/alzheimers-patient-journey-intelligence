from fastapi.testclient import TestClient
from app.main import app
from app.search import rank
from test_agents import setup

def test_rank():
    passages = [{"text": "Sleep is normal."}, {"text": "Family reports memory loss."}]
    assert [h["text"] for h in rank("memory", passages)] == ["Family reports memory loss."]
    assert rank("the of", passages) == []

def test_search_cites_line_and_is_patient_scoped():
    mine, h = setup("search1")
    theirs, other = setup("search2")
    c = TestClient(app)
    for pid, headers, text in [(mine, h, b"Intro\n\nDaughter reports wandering."), (theirs, other, b"Wandering at night, private.")]:
        assert c.post(f"/api/v1/patients/{pid}/documents", files={"file": ("n.txt", text)}, headers=headers).status_code == 201
    hits = c.get(f"/api/v1/patients/{mine}/search?q=wandering", headers=h).json()["results"]
    assert [(x["line"], x["text"]) for x in hits] == [(3, "Daughter reports wandering.")]
    assert c.get(f"/api/v1/patients/{theirs}/search?q=wandering", headers=h).status_code == 404
