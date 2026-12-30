from fastapi.testclient import TestClient
from sqlalchemy import select
from app import ratelimit
from app.main import app
from app.models import AuditLog, Session
from test_agents import setup

def test_sign_in_is_limited_recovers_and_is_audited(monkeypatch):
    setup("limit1")
    ratelimit.reset()
    clock = [1000.0]
    monkeypatch.setattr(ratelimit, "now", lambda: clock[0])
    c = TestClient(app)
    send = lambda pw: c.post("/api/v1/auth/token", json={"username": "limit1", "password": pw})
    assert [send("bad").status_code for _ in range(5)] == [401] * 5
    blocked = send("pw")
    assert blocked.status_code == 429 and int(blocked.headers["retry-after"]) > 0
    clock[0] += ratelimit.WINDOW + 1
    assert send("pw").status_code == 200
    with Session() as s:
        actions = set(s.scalars(select(AuditLog.action)))
    assert {"login_failed", "login_blocked", "login_succeeded"} <= actions
    ratelimit.reset()
