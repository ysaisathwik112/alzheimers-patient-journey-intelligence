import io, re
from fastapi.testclient import TestClient
from app import ratelimit
from app.imaging import report_findings
from app.main import app

def test_signup_reset_and_isolation(capsys, monkeypatch):
    monkeypatch.delenv("SMTP_PASSWORD", raising=False)
    ratelimit.reset()
    c, email = TestClient(app), "new.user@gmail.com"
    def code():
        assert c.post("/api/v1/auth/code", json={"email": email}).status_code == 204
        return re.search(r": (\d{6})", capsys.readouterr().out)[1]
    real = code()
    wrong = "000000" if real != "000000" else "111111"
    body = {"email": email, "password": "long-password-1", "code": wrong}
    assert c.post("/api/v1/auth/register", json=body).status_code == 400
    out = c.post("/api/v1/auth/register", json={**body, "code": real})
    assert out.status_code == 201
    h = {"Authorization": f"Bearer {out.json()['access_token']}"}
    items = c.get("/api/v1/patients", headers=h).json()["items"]
    assert len(items) == 8 and all(p["code"].startswith("U") for p in items)
    assert c.post("/api/v1/auth/reset", json={**body, "password": "long-password-2", "code": code()}).status_code == 204
    login = lambda pw: c.post("/api/v1/auth/token", json={"username": email, "password": pw}).status_code
    assert (login("long-password-1"), login("long-password-2")) == (401, 200)
    assert c.post("/api/v1/auth/code", json={"email": "not-an-address"}).status_code == 422
    assert c.post("/api/v1/auth/google", json={"credential": "x"}).status_code == 503

def test_report_findings_handle_negation():
    out = report_findings("Bilateral hippocampal atrophy is seen. No acute infarct.")
    assert [(f["finding"].split()[0], f["stated"]) for f in out] == [("Hippocampal", "present"), ("Infarct", "absent")]
