import json
from fastapi.testclient import TestClient
from app.llm import get_provider
from app.main import app
from app.models import Clinician, Session
from app.security import read_token
from test_agents import setup
from test_consent import grant

class StandIn:
    def embed(self, texts):
        return [[1.0]] * len(texts)
    def generate(self, system, prompt):
        ids = {s["kind"]: s["n"] for s in json.loads(prompt)["sources"]}
        return json.dumps({"claims": [{"text": "a", "sources": [ids["patient"]]}, {"text": "b", "sources": [ids["research"]]},
                                      {"text": "c", "sources": list(ids.values())}]})

def test_evidence_kinds_and_removal():
    pid, h = setup("evidence1")
    with Session() as s:
        s.add(Clinician(user_id=read_token(h["Authorization"].split()[1]))); s.commit()
    c = TestClient(app)
    c.post(f"/api/v1/patients/{pid}/documents", files={"file": ("n.txt", b"Quokka visit note.")}, headers=h)
    sid = c.post("/api/v1/library", data={"title": "Paper", "reference": "made-up ref", "permission": "own text"},
                 files={"file": ("p.txt", b"Quokka research text.")}, headers=h).json()["id"]
    grant(pid)
    app.dependency_overrides[get_provider] = StandIn
    try:
        out = c.post(f"/api/v1/patients/{pid}/ask", json={"question": "quokka?"}, headers=h).json()
        assert [x["kind"] for x in out["claims"]] == ["patient", "research", "mixed"]
    finally:
        app.dependency_overrides.clear()
    assert c.delete(f"/api/v1/library/{sid}", headers=h).status_code == 204
    assert c.get("/api/v1/library/search?q=quokka", headers=h).json()["results"] == []
