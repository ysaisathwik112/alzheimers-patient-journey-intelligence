from fastapi import Depends, FastAPI, HTTPException, Query, Request
from . import ratelimit
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import func, select
import jwt
from typing import Literal
from .agents import load_analysis, run_workflow
from .models import Clinician, Review, AgentEvent, AgentRun, Assessment, AuditLog, Base, Patient, Permission, Session, User, engine
from .security import DISABLED, hash_password, make_token, read_token, secret, verify_password

DISCLAIMER = ("This platform is an experimental AI-assisted research and clinical-information analysis prototype. "
              "Its outputs may be incomplete or incorrect and must not be used as a diagnosis or as a replacement "
              "for qualified healthcare professionals.")
secret()  # fail at startup if unset
Base.metadata.create_all(engine)
app = FastAPI(title="Alzheimer's Patient Journey Intelligence", description=DISCLAIMER)
bearer = HTTPBearer(auto_error=False)

def db():
    with Session() as s:
        yield s

def current_user(c: HTTPAuthorizationCredentials | None = Depends(bearer), s=Depends(db)) -> int:
    try:
        uid = read_token(c.credentials) if c else None
    except (jwt.InvalidTokenError, ValueError):
        uid = None
    user = s.get(User, uid) if uid is not None else None
    if not user or user.password_hash == DISABLED:
        raise HTTPException(401, "Not authenticated")
    return uid

class Login(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=200)

@app.get("/health")
def health():
    return {"status": "ok"}

UNKNOWN_HASH = hash_password("unused")  # keeps unknown-user timing close to a wrong password

@app.post("/api/v1/auth/token")
def login(body: Login, request: Request, s=Depends(db)):
    address = request.client.host if request.client else "unknown"
    user = s.scalar(select(User).where(func.lower(User.username) == body.username.strip().lower()))

    def record(action: str, allowed: bool):
        s.add(AuditLog(user_id=user.id if user else 0, action=action, patient_id=None, allowed=allowed))
        s.commit()

    wait = ratelimit.attempt(address, body.username)
    if wait:
        record("login_blocked", False)
        raise HTTPException(429, "Too many sign-in attempts. Try again later", headers={"Retry-After": str(wait)})
    ok = verify_password(body.password, user.password_hash if user else UNKNOWN_HASH)
    if not user or not ok:
        record("login_failed", False)
        raise HTTPException(401, "Invalid credentials")
    ratelimit.succeeded(address, body.username)
    record("login_succeeded", True)
    return {"access_token": make_token(user.id), "token_type": "bearer"}

@app.get("/api/v1/patients")
def patients(page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100), q_code: str = Query("", alias="q", max_length=20),
             uid=Depends(current_user), s=Depends(db)):
    s.add(AuditLog(user_id=uid, action="list_patients", patient_id=None, allowed=True))
    s.commit()
    q = select(Patient).join(Permission).where(Permission.user_id == uid)
    if q_code.strip():
        q = q.where(Patient.code.icontains(q_code.strip(), autoescape=True))
    total = s.scalar(select(func.count()).select_from(q.subquery()))
    rows = s.scalars(q.order_by(Patient.id).offset((page - 1) * size).limit(size))
    return {"total": total, "page": page,
            "items": [{"id": p.id, "code": p.code, "synthetic": p.synthetic} for p in rows]}

@app.get("/api/v1/patients/{pid}/journey")
def journey(pid: int, uid=Depends(current_user), s=Depends(db)):
    allowed = s.get(Permission, (uid, pid)) is not None
    s.add(AuditLog(user_id=uid, action="read_journey", patient_id=pid, allowed=allowed))
    s.commit()
    if not allowed:
        raise HTTPException(404, "Patient not found")
    p = s.get(Patient, pid)
    return {"patient": p.code, "synthetic": p.synthetic, "disclaimer": DISCLAIMER, **load_analysis(pid)}

class RunRequest(BaseModel):
    operation: Literal["summary", "cognitive", "functional", "validate", "imaging", "auto"]
    goal: str = Field("", max_length=300)

def require_patient(s, uid: int, pid: int, action: str):
    allowed = s.get(Permission, (uid, pid)) is not None
    s.add(AuditLog(user_id=uid, action=action, patient_id=pid, allowed=allowed))
    s.commit()
    if not allowed:
        raise HTTPException(404, "Patient not found")

def run_view(s, run: AgentRun) -> dict:
    events = s.scalars(select(AgentEvent).where(AgentEvent.run_id == run.id).order_by(AgentEvent.id))
    fields = ("agent", "tool", "status", "attempts", "duration_ms", "evidence")
    return {"run_id": run.id, "operation": run.operation, "status": run.status, "result": run.result,
            "events": [{f: getattr(e, f) for f in fields} for e in events], "disclaimer": DISCLAIMER}

@app.post("/api/v1/patients/{pid}/agent-runs", status_code=201)
def create_run(pid: int, body: RunRequest, uid=Depends(current_user), s=Depends(db)):
    require_patient(s, uid, pid, "agent_run")
    out = run_workflow(pid, body.operation, body.goal)
    run = AgentRun(user_id=uid, patient_id=pid, operation=body.operation,
                   status=out["status"], result=out["result"])
    s.add(run); s.flush()
    s.add_all(AgentEvent(run_id=run.id, **e) for e in out["events"])
    s.commit()
    return run_view(s, run)

@app.get("/api/v1/agent-runs/{run_id}")
def get_run(run_id: int, uid=Depends(current_user), s=Depends(db)):
    run = s.get(AgentRun, run_id)
    if not run:
        raise HTTPException(404, "Run not found")
    require_patient(s, uid, run.patient_id, "read_agent_run")
    return run_view(s, run)

class ReviewRequest(BaseModel):
    decision: Literal["confirm", "reject"]
    reason: str = Field(min_length=5, max_length=500)

def require_record(s, pid: int, aid: int):
    record = s.get(Assessment, aid)
    if not record or record.patient_id != pid:
        raise HTTPException(404, "Record not found")

@app.post("/api/v1/patients/{pid}/assessments/{aid}/reviews", status_code=201)
def add_review(pid: int, aid: int, body: ReviewRequest, uid=Depends(current_user), s=Depends(db)):
    require_patient(s, uid, pid, "review_attempt")
    if not s.get(Clinician, uid):
        s.add(AuditLog(user_id=uid, action="review_denied_role", patient_id=pid, allowed=False))
        s.commit()
        raise HTTPException(403, "Clinician role required")
    require_record(s, pid, aid)
    review = Review(assessment_id=aid, user_id=uid, decision=body.decision, reason=body.reason)
    s.add(review)
    s.commit()
    return {"review_id": review.id, "decision": review.decision}

@app.get("/api/v1/patients/{pid}/assessments/{aid}/reviews")
def list_reviews(pid: int, aid: int, uid=Depends(current_user), s=Depends(db)):
    require_patient(s, uid, pid, "read_reviews")
    require_record(s, pid, aid)
    rows = s.scalars(select(Review).where(Review.assessment_id == aid).order_by(Review.id))
    return [{"decision": r.decision, "reason": r.reason, "user_id": r.user_id, "at": r.at} for r in rows]

from .document_api import build_router
app.include_router(build_router(db, current_user, require_patient))

from .estimate import build_estimate_router
app.include_router(build_estimate_router(db, current_user, require_patient))

from .mri import build_mri_router
app.include_router(build_mri_router(db, current_user, require_patient))

from .library import build_library_router
app.include_router(build_library_router(db, current_user))

from .overview import build_overview_router
app.include_router(build_overview_router(db, current_user, require_patient, DISCLAIMER))

from .history import build_history_router
app.include_router(build_history_router(db, current_user, require_patient))

class PasswordChange(BaseModel):
    current: str = Field(max_length=200)
    new: str = Field(min_length=12, max_length=200)

@app.post("/api/v1/auth/password", status_code=204)
def change_password(body: PasswordChange, uid=Depends(current_user), s=Depends(db)):
    user = s.get(User, uid)
    if ratelimit.attempt("password-change", user.username):
        raise HTTPException(429, "Too many attempts. Try again later")
    if not verify_password(body.current, user.password_hash):
        raise HTTPException(403, "Current password is wrong")
    ratelimit.succeeded("password-change", user.username)
    user.password_hash = hash_password(body.new)
    s.add(AuditLog(user_id=uid, action="password_changed", patient_id=None, allowed=True))
    s.commit()

from .consent import build_consent_router
app.include_router(build_consent_router(db, current_user, require_patient))

from .auth import build_auth_router
app.include_router(build_auth_router(db))

# Serve the built web interface; keep this last so API routes match first.
from pathlib import Path
from fastapi.staticfiles import StaticFiles
dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
