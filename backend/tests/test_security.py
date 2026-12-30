import re
from fastapi.testclient import TestClient
from app.main import app

def test_every_patient_route_requires_sign_in():
    c, checked = TestClient(app), 0
    for path, ops in app.openapi()["paths"].items():
        if "{pid}" in path or "agent-runs" in path or path.endswith("/patients"):
            for method in ops:
                assert c.request(method, re.sub(r"\{\w+\}", "1", path)).status_code == 401, (method, path)
                checked += 1
    assert checked >= 12
