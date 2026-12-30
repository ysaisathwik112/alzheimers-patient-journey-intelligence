"""Predict the next normalized assessment score (0 worst, 1 best) from earlier visits.
SYNTHETIC data only: results test the pipeline and say nothing about Alzheimer's disease."""
import json, random, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
import sklearn
import statsmodels.api as sm
from xgboost import XGBRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.journey import SCALES
from app.seed import generate

KEYS = list(SCALES)
GROUPS = {"last_score": [0], "trend": [1, 2], "history": [3, 4], "horizon": [5], "instrument": list(range(6, 6 + len(KEYS)))}
SEED = 42

def examples(patients):
    out = []
    for code, _, rows in patients:
        series = defaultdict(lambda: defaultdict(set))
        for r in rows:
            series[(r["instrument"], r["version"])][r["administered"]].add(r["score"])
        for key, by_date in series.items():
            lo, hi, up = SCALES[key]
            points = []
            for day, scores in sorted(by_date.items()):
                s = next(iter(scores))
                if len(scores) == 1 and lo <= s <= hi:  # drop conflicts and impossible values
                    h = (s - lo) / (hi - lo)
                    points.append((day, h if up else 1 - h))
            for i in range(1, len(points)):
                past, (day, target) = points[:i], points[i]
                years = (past[-1][0] - past[0][0]).days / 365
                x = [past[-1][1],
                     past[-1][1] - past[-2][1] if i > 1 else 0,
                     (past[-1][1] - past[0][1]) / years if years else 0,
                     float(np.mean([v for _, v in past])), i,
                     (day - past[-1][0]).days / 365,
                     *[float(key == k) for k in KEYS]]
                out.append({"patient": code, "date": day, "x": x, "y": target})
    return out

def split(rows):
    """Patient-level 60/20/20 split plus a time cutoff: train before it, evaluate from it."""
    ids = sorted({r["patient"] for r in rows})
    random.Random(SEED).shuffle(ids)
    a, b = int(0.6 * len(ids)), int(0.8 * len(ids))
    cutoff = sorted(r["date"] for r in rows)[len(rows) // 2]
    pick = lambda group, early: [r for r in rows if r["patient"] in group and (r["date"] < cutoff) == early]
    return pick(set(ids[:a]), True), pick(set(ids[a:b]), False), pick(set(ids[b:]), False), cutoff

def arrays(rows):
    return np.array([r["x"] for r in rows]), np.array([r["y"] for r in rows])

def patient_ci(rows, errors, n=1000):
    by = defaultdict(list)
    for r, e in zip(rows, errors):
        by[r["patient"]].append(e)
    groups, rng = list(by.values()), np.random.default_rng(SEED)
    means = [np.mean(np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])) for _ in range(n)]
    return [round(float(q), 4) for q in np.quantile(means, [0.025, 0.975])]

def mixed_effects(train, everyone):
    """Fixed effects plus a patient random intercept. A new patient's intercept is estimated
    only from that patient's visits dated before the one being predicted."""
    design = lambda rows: sm.add_constant(np.array([r["x"][:-1] for r in rows]), has_constant="add")  # drop one dummy
    fit = sm.MixedLM(np.array([r["y"] for r in train]), design(train), groups=[r["patient"] for r in train]).fit()
    var_u, var_e = float(np.asarray(fit.cov_re)[0, 0]), float(fit.scale)
    past = defaultdict(list)
    for r, fixed in zip(everyone, design(everyone) @ np.asarray(fit.fe_params)):
        past[r["patient"]].append((r["date"], r["y"] - fixed))

    def predict(rows):
        out = design(rows) @ np.asarray(fit.fe_params)
        for i, r in enumerate(rows):
            res = [e for day, e in past[r["patient"]] if day < r["date"]]
            if res:
                out[i] += var_u / (var_u + var_e / len(res)) * np.mean(res)
        return out

    return predict

def main():
    everyone = examples(generate())
    train, val, test, cutoff = split(everyone)
    (xt, yt), (xv, yv), (xs, ys) = arrays(train), arrays(val), arrays(test)
    models = {"ridge": lambda: make_pipeline(StandardScaler(), Ridge()),
              "random_forest": lambda: RandomForestRegressor(n_estimators=200, min_samples_leaf=5, random_state=SEED),
              "xgboost": lambda: XGBRegressor(n_estimators=200, max_depth=3, learning_rate=0.05, random_state=SEED, n_jobs=1)}
    fitted = {n: f().fit(xt, yt) for n, f in models.items()}
    predict = {"last_value": lambda x: x[:, 0], **{n: m.predict for n, m in fitted.items()}}
    predict = {n: (lambda f: lambda rows: f(arrays(rows)[0]))(f) for n, f in predict.items()}
    predict["mixed_effects"] = mixed_effects(train, everyone)
    results = {}
    for name, f in predict.items():
        residual = np.abs(yv - f(val))
        level = min(1, np.ceil((len(yv) + 1) * 0.9) / len(yv))
        q = float(np.quantile(residual, level, method="higher"))
        err = np.abs(ys - f(test))
        results[name] = {"val_mae": round(float(residual.mean()), 4), "test_mae": round(float(err.mean()), 4),
                         "test_mae_95ci": patient_ci(test, err), "interval_halfwidth": round(q, 4),
                         "test_coverage_90": round(float((err <= q).mean()), 3)}
    best = min(results, key=lambda n: results[n]["val_mae"])  # chosen on validation only
    gap = np.abs(ys - predict[best](test)) - np.abs(ys - predict["last_value"](test))
    paired = {"mean_difference": round(float(gap.mean()), 4), "ci95": patient_ci(test, gap)}
    ablation = {}
    for group, cols in GROUPS.items():
        keep = [i for i in range(xt.shape[1]) if i not in cols]
        m = models["ridge"]().fit(xt[:, keep], yt)
        ablation[group] = round(float(np.abs(yv - m.predict(xv[:, keep])).mean()), 4)
    out = {"data": "synthetic", "seed": SEED, "sklearn": sklearn.__version__, "cutoff": cutoff.isoformat(),
           "examples": {"train": len(train), "validation": len(val), "test": len(test)},
           "selected_on_validation": best, "selected_minus_last_value_test": paired, "results": results, "ridge_ablation_val_mae": ablation}
    (ROOT / "experiments" / "results.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))

if __name__ == "__main__":
    main()
