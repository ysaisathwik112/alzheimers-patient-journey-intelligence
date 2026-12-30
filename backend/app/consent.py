from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from .models import AuditLog, Clinician, Consent

class NewConsent(BaseModel):
    purpose: Literal["external_ai", "research_use"]
    granted: bool
    note: str = Field(min_length=5, max_length=300)

def has_consent(s, pid: int, purpose: str) -> bool:
    latest = s.scalar(select(Consent).where(Consent.patient_id == pid, Consent.purpose == purpose)
                      .order_by(Consent.id.desc()).limit(1))
    return bool(latest and latest.granted)

def build_consent_router(db, current_user, require_patient) -> APIRouter:
    router = APIRouter(prefix="/api/v1/patients/{pid}/consents")

    @router.get("")
    def consents(pid: int, uid=Depends(current_user), s=Depends(db)):
        require_patient(s, uid, pid, "read_consent")
        rows = s.scalars(select(Consent).where(Consent.patient_id == pid).order_by(Consent.id))
        return [{"purpose": c.purpose, "granted": c.granted, "note": c.note, "at": c.at} for c in rows]

    @router.post("", status_code=201)
    def record(pid: int, body: NewConsent, uid=Depends(current_user), s=Depends(db)):
        require_patient(s, uid, pid, "record_consent")
        if not s.get(Clinician, uid):
            raise HTTPException(403, "Clinician role required")
        s.add(Consent(patient_id=pid, user_id=uid, **body.model_dump()))
        s.commit()

    return router
