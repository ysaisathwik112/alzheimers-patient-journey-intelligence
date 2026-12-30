from fastapi.testclient import TestClient
from app import ratelimit
from app.llm import get_provider
from app.main import app
from app.models import Consent, Session, User
from app.users import add_user, disable_user
from test_agents import setup

def grant(pid, granted=True):
    with Session() as s:
        s.add(Consent(patient_id=pid, user_id=1, purpose="external_ai", granted=granted, note="test entry")); s.commit()

def test_ask_needs_current_consent():
    pid, h = setup("consent1")
    c, url = TestClient(app), f"/api/v1/patients/{pid}/ask"
    app.dependency_overrides[get_provider] = lambda: None
    try:
        assert c.post(url, json={"question": "anything"}, headers=h).status_code == 403
        grant(pid); grant(pid, False)
        assert c.post(url, json={"question": "anything"}, headers=h).status_code == 403
    finally:
        app.dependency_overrides.clear()

def test_roles_password_change_and_disable():
    setup("acct-seed")
    ratelimit.reset()
    with Session() as s:
        add_user(s, "viewer1", "long-password-1", "viewer", ["acct-seed"]); s.commit()
    c = TestClient(app)
    login = lambda pw: c.post("/api/v1/auth/token", json={"username": "viewer1", "password": pw})
    h = {"Authorization": f"Bearer {login('long-password-1').json()['access_token']}"}
    pid = c.get("/api/v1/patients", headers=h).json()["items"][0]["id"]
    consent = {"purpose": "external_ai", "granted": True, "note": "not allowed"}
    assert c.post(f"/api/v1/patients/{pid}/consents", json=consent, headers=h).status_code == 403
    change = {"current": "long-password-1", "new": "long-password-2"}
    assert c.post("/api/v1/auth/password", json=change, headers=h).status_code == 204
    assert login("long-password-1").status_code == 401 and login("long-password-2").status_code == 200
    with Session() as s:
        disable_user(s, "viewer1"); s.commit()
    assert c.get("/api/v1/patients", headers=h).status_code == 401
    assert login("long-password-2").status_code == 401
