import json
import httpx
from fastapi.testclient import TestClient
from app.llm import Gemini, get_provider
from app.main import app
from test_agents import setup
from test_consent import grant

class StandIn:
    def embed(self, texts):
        return [[1.0, 0.0] if ("forget" in t or "memory" in t) else [0.0, 1.0] for t in texts]
    def generate(self, system, prompt):
        assert "private" not in prompt
        return json.dumps({"claims": [{"text": "Forgetfulness reported.", "sources": [1]},
                                      {"text": "Invented.", "sources": [99]}, {"text": "Uncited.", "sources": []}]})

def test_ask_is_scoped_and_validates_citations():
    mine, h = setup("rag1")
    theirs, other = setup("rag2")
    c = TestClient(app)
    for pid, hd, text in [(mine, h, b"Sleeps well.\nSon says she is forgetful."), (theirs, other, b"private memory note")]:
        c.post(f"/api/v1/patients/{pid}/documents", files={"file": ("n.txt", text)}, headers=hd)
    grant(mine)
    app.dependency_overrides[get_provider] = StandIn
    try:
        body = {"question": "Any memory concerns?"}
        out = c.post(f"/api/v1/patients/{mine}/ask", json=body, headers=h).json()
        assert [x["text"] for x in out["claims"]] == ["Forgetfulness reported."] and out["dropped"] == 2
        assert out["sources"][0]["line"] == 2
        assert c.post(f"/api/v1/patients/{theirs}/ask", json=body, headers=h).status_code == 404
    finally:
        app.dependency_overrides.clear()

def test_gemini_request_shape():
    def handler(req):
        assert req.headers["x-goog-api-key"] == "k" and "k=" not in str(req.url)
        return httpx.Response(200, json={"embeddings": [{"values": [1.0]}]})
    g = Gemini("k", "m", "e", httpx.Client(transport=httpx.MockTransport(handler)))
    assert g.embed(["x"]) == [[1.0]]
