"""Visits and medications. Entries are added, never edited. No dosing and no interaction checks."""
import random
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from .models import Assessment, AuditLog, Clinician, Medication, Patient, Session, Visit

class NewVisit(BaseModel):
    on: date
    note: str = Field(min_length=3, max_length=500)

class NewMedication(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    start: date
    end: date | None = None

def seed_history(s, seed: int = 42) -> int:
    """SYNTHETIC visits and medications for synthetic patients. Does nothing if visits exist."""
    if s.scalar(select(func.count(Visit.id))):
        return 0
    rng, added = random.Random(seed), 0
    for p in s.scalars(select(Patient).where(Patient.synthetic).order_by(Patient.id)):
        days = sorted(set(s.scalars(select(Assessment.administered).where(
            Assessment.patient_id == p.id, Assessment.administered <= date.today()))))
        s.add_all(Visit(patient_id=p.id, on=d, note="Assessment visit", origin="synthetic") for d in days)
        added += len(days)
        if days and rng.random() < 0.5:
            i = rng.randrange(len(days))
            s.add(Medication(patient_id=p.id, name=rng.choice(["donepezil", "memantine", "rivastigmine"]), start=days[i],
                             end=days[-1] if i < len(days) - 1 and rng.random() < 0.3 else None, origin="synthetic"))
    return added

def history_events(s, pid: int) -> list[dict]:
    out = [{"date": v.on.isoformat(), "kind": "visit", "text": v.note, "origin": v.origin}
           for v in s.scalars(select(Visit).where(Visit.patient_id == pid))]
    for m in s.scalars(select(Medication).where(Medication.patient_id == pid)):
        out.append({"date": m.start.isoformat(), "kind": "medication started", "text": m.name, "origin": m.origin})
        if m.end:
            out.append({"date": m.end.isoformat(), "kind": "medication stopped", "text": m.name, "origin": m.origin})
    return sorted(out, key=lambda e: (e["date"], e["kind"], e["text"]))

def build_history_router(db, current_user, require_patient) -> APIRouter:
    router = APIRouter(prefix="/api/v1/patients/{pid}")

    def check(s, uid, pid, days):
        require_patient(s, uid, pid, "add_history")
        if not s.get(Clinician, uid):
            raise HTTPException(403, "Clinician role required")
        born = s.get(Patient, pid).birth_date
        if any(not born <= d <= date.today() for d in days):
            raise HTTPException(422, "Date must be between birth and today")

    @router.get("/history")
    def history(pid: int, uid=Depends(current_user), s=Depends(db)):
        require_patient(s, uid, pid, "read_history")
        return history_events(s, pid)

    @router.post("/visits", status_code=201)
    def add_visit(pid: int, body: NewVisit, uid=Depends(current_user), s=Depends(db)):
        check(s, uid, pid, [body.on])
        s.add(Visit(patient_id=pid, on=body.on, note=body.note, origin="clinician entered"))
        s.commit()

    @router.post("/medications", status_code=201)
    def add_medication(pid: int, body: NewMedication, uid=Depends(current_user), s=Depends(db)):
        check(s, uid, pid, [d for d in (body.start, body.end) if d])
        if body.end and body.end < body.start:
            raise HTTPException(422, "End date is before start date")
        s.add(Medication(patient_id=pid, **body.model_dump(), origin="clinician entered"))
        s.commit()

    return router

if __name__ == "__main__":  # adds synthetic history to a database seeded before this feature
    with Session() as session:
        print("visits added:", seed_history(session))
        session.commit()
