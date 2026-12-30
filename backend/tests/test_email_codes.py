import smtplib
from fastapi.testclient import TestClient
from app import ratelimit
from app.main import app
from test_agents import setup

def test_codes_are_mailed_to_any_address_and_owner(monkeypatch):
    sent = []
    class Fake:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def login(self, user, password): assert password == "abcdabcdabcdabcd"
        def send_message(self, m): sent.append(m["To"])
    monkeypatch.setattr(smtplib, "SMTP_SSL", Fake)
    monkeypatch.setenv("SMTP_USER", "owner@gmail.com")
    monkeypatch.setenv("SMTP_PASSWORD", "abcd abcd abcd abcd")
    setup("localowner")
    ratelimit.reset()
    c = TestClient(app)
    ask = lambda e: c.post("/api/v1/auth/code", json={"email": e}).status_code
    assert ask("Person@college.edu ") == 204 and ask("localowner") == 204 and ask("nonsense") == 422
    assert sent == ["person@college.edu", "owner@gmail.com"]
