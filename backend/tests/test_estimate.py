import pytest
from fastapi.testclient import TestClient
from app.estimate import get_bundle
from app.main import app
from test_agents import setup

def test_estimate_uses_record_and_is_scoped():
    pd = pytest.importorskip("pandas")
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    cols = ["Age", "male", "MMSE"]
    x = pd.DataFrame([[70, 0, 29], [80, 1, 18]], columns=cols)
    bundle = {"model": make_pipeline(StandardScaler(), LogisticRegression()).fit(x, [0, 1]),
              "features": cols, "ranges": {"Age": [60, 75]}}
    mine, h = setup("est1")
    _, other = setup("est2")
    app.dependency_overrides[get_bundle] = lambda: (bundle, "test")
    try:
        c, url = TestClient(app), f"/api/v1/patients/{mine}/estimate"
        body = {"male": 0, "eTIV": 1500, "nWBV": 0.72, "ASF": 1.2}
        out = c.post(url, json=body, headers=h).json()
        assert out["mmse"]["score"] == 22 and out["age"] == 82 and len(out["warnings"]) == 1
        assert c.post(url, json=body, headers=other).status_code == 404
    finally:
        app.dependency_overrides.clear()
