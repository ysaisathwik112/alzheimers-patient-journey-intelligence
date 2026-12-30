
from datetime import date
from types import SimpleNamespace as NS
from fastapi.testclient import TestClient
from app.main import app
from app.models import Patient, Permission, Session, User
from app.security import hash_password
from app.journey import analyze
from app.seed import generate

def row(i, score, day, version="11", instrument="ADAS-Cog"):
    return NS(id=i, instrument=instrument, version=version, score=score, administered=day, source="t", status="unverified")

def test_versions_not_mixed_and_direction():
    out = analyze([row(1, 10, date(2020,1,1)), row(2, 20, date(2021,1,1)), row(3, 30, date(2022,1,1), "13")], date(1940,1,1))
    assert [(c["version"], c["delta"], c["direction"]) for c in out["changes"]] == [("11", 10, "worsened")]

def test_flags():
    d = date(2020,1,1)
    out = analyze([row(1, 10, d), row(2, 10, d), row(3, 12, d), row(4, 99, d), row(5, 5, date(2999,1,1))], date(1940,1,1))
    assert [w["type"] for w in out["warnings"]] == ["duplicate", "conflicting_scores", "score_out_of_range", "impossible_date"]
    assert out["changes"] == []

def test_auth_and_patient_isolation():
    with Session() as s:
        u = User(username="a", password_hash=hash_password("pw"))
        mine, other = Patient(code="A", birth_date=date(1940,1,1)), Patient(code="B", birth_date=date(1940,1,1))
        s.add_all([u, mine, other]); s.flush()
        s.add(Permission(user_id=u.id, patient_id=mine.id)); s.commit()
        ids = mine.id, other.id
    c = TestClient(app)
    assert c.get("/api/v1/patients").status_code == 401
    assert c.post("/api/v1/auth/token", json={"username": "a", "password": "no"}).status_code == 401
    token = c.post("/api/v1/auth/token", json={"username": "a", "password": "pw"}).json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    assert c.get("/api/v1/patients", headers=h).json()["total"] == 1
    assert c.get(f"/api/v1/patients/{ids[0]}/journey", headers=h).status_code == 200
    assert c.get(f"/api/v1/patients/{ids[1]}/journey", headers=h).status_code == 404

def test_generator_reproducible():
    assert list(generate(20)) == list(generate(20))
