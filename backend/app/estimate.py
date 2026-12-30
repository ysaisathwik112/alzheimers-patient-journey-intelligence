"""Research estimate from the OASIS logistic model. Not a diagnosis or a forecast."""
import hashlib, math, os
from datetime import date
from functools import lru_cache
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from .agents import load_analysis
from .models import Patient, Prediction

NOTE = ("Research only, not a diagnosis. Trained on 136 OASIS subjects, about half demented, so the score is not "
        "a real-world probability. Not validated for this patient population.")

@lru_cache
def load(path: str):
    import joblib  # unpickling runs code: the path is set only by the operator
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    return joblib.load(path), digest

def get_bundle():
    path = os.getenv("OASIS_MODEL_PATH")
    if not path or not os.path.isfile(path):
        raise HTTPException(503, "Estimate model is not configured")
    return load(path)

class Inputs(BaseModel):
    male: int = Field(ge=0, le=1)
    SES: float | None = Field(None, ge=1, le=5)
    eTIV: float = Field(ge=900, le=2500)
    nWBV: float = Field(ge=0.5, le=0.95)
    ASF: float = Field(ge=0.5, le=2)

def build_estimate_router(db, current_user, require_patient) -> APIRouter:
    router = APIRouter()

    @router.post("/api/v1/patients/{pid}/estimate")
    def estimate(pid: int, body: Inputs, uid=Depends(current_user), s=Depends(db), loaded=Depends(get_bundle)):
        require_patient(s, uid, pid, "model_estimate")
        import pandas as pd
        bundle, digest = loaded
        data = load_analysis(pid)
        bad = {w["record_id"] for w in data["warnings"]}
        usable = [e for e in data["events"] if e["instrument"] == "MMSE" and e["status"] != "rejected"
                  and e["record_id"] not in bad]
        # any same-day disagreement makes that day unusable
        usable = [e for e in usable if len({x["score"] for x in usable if x["date"] == e["date"]}) == 1]
        if not usable:
            raise HTTPException(422, "No usable MMSE record. Review flagged records first")
        mmse = usable[-1]
        born, day = s.get(Patient, pid).birth_date, date.fromisoformat(mmse["date"])
        age = day.year - born.year - ((day.month, day.day) < (born.month, born.day))
        if age < 60:
            raise HTTPException(422, "Model applies only from age 60")
        values = {**body.model_dump(), "Age": age, "MMSE": mmse["score"]}
        cols, model = bundle["features"], bundle["model"]
        x = pd.DataFrame([{c: math.nan if values[c] is None else values[c] for c in cols}], columns=cols)
        score = float(model.predict_proba(x)[0, 1])
        weights = model[:-1].transform(x)[0] * model[-1].coef_[0]
        warnings = [f"{c} is outside the range seen in training" for c, (lo, hi) in bundle["ranges"].items()
                    if values[c] is not None and not lo <= values[c] <= hi]
        s.add(Prediction(patient_id=pid, user_id=uid, model_sha256=digest, score=score,
                         inputs={**values, "mmse_record_id": mmse["record_id"]}))
        s.commit()
        return {"score": score, "age": age, "mmse": mmse, "warnings": warnings, "note": NOTE,
                "contributions": {c: round(float(w), 3) for c, w in zip(cols, weights)}}

    return router
