"""Moves SYNTHETIC history so each patient's latest visit falls in 2026. Intervals are kept.
Uploaded and clinician-entered data is never changed. Safe to run repeatedly."""
from datetime import date, timedelta
from sqlalchemy import select
from .models import Assessment, Medication, Patient, Visit

def refresh_synthetic_dates(s) -> int:
    newest, moved = min(date.today(), date(2026, 12, 20)), 0
    for p in s.scalars(select(Patient).where(Patient.synthetic)).all():
        records = s.scalars(select(Assessment).where(Assessment.patient_id == p.id,
                                                      Assessment.source.startswith("synthetic:"))).all()
        if not records:
            continue
        last = max(r.administered for r in records)
        if last >= date(2026, 1, 1):
            continue
        delta = newest - timedelta((p.id * 37) % 300) - last
        for r in records:
            r.administered += delta
        for v in s.scalars(select(Visit).where(Visit.patient_id == p.id, Visit.origin == "synthetic")):
            v.on += delta
        for m in s.scalars(select(Medication).where(Medication.patient_id == p.id, Medication.origin == "synthetic")):
            m.start += delta
            if m.end:
                m.end += delta
        moved += 1
    return moved
