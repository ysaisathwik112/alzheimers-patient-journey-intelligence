from datetime import date
from sqlalchemy import select
from app.models import Assessment, Session
from app.refresh_dates import refresh_synthetic_dates
from test_agents import setup

def test_only_synthetic_records_move_and_only_once():
    pid, _ = setup("dates1")  # its records have source "test"
    with Session() as s:
        for day in (date(2021, 1, 1), date(2022, 1, 1)):
            s.add(Assessment(patient_id=pid, instrument="MoCA", version="8.1", score=20, administered=day, source="synthetic:x"))
        s.commit()
        assert refresh_synthetic_dates(s) >= 1
        s.commit()
        rows = s.scalars(select(Assessment).where(Assessment.patient_id == pid)).all()
        moved = sorted(r.administered for r in rows if r.source != "test")
        assert moved[-1].year == 2026 and (moved[1] - moved[0]).days == 365
        assert max(r.administered for r in rows if r.source == "test") == date(2022, 1, 1)
        assert refresh_synthetic_dates(s) == 0
