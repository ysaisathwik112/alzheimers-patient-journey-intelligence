from fastapi.testclient import TestClient
from app.main import app
from test_agents import setup

def test_search_is_literal_and_scoped():
    _, h = setup("findme")
    setup("findother")
    c = TestClient(app)
    codes = lambda q: [p["code"] for p in c.get("/api/v1/patients", params={"q": q}, headers=h).json()["items"]]
    assert codes("FIND") == ["findme"] and codes("findother") == [] and codes("%") == []
