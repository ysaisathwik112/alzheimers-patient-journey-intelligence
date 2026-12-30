"""Dashboard counts and patient report. Everything is limited to the user's permitted patients."""
import re
from collections import defaultdict
from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from .agents import load_analysis
from .history import history_events
from .journey import analyze
from .models import AgentRun, Assessment, Document, Fact, Patient, Permission, Review, Scan

def build_overview_router(db, current_user, require_patient, disclaimer: str) -> APIRouter:
    router = APIRouter(prefix="/api/v1")

    @router.get("/dashboard")
    def dashboard(uid=Depends(current_user), s=Depends(db)):
        mine = select(Permission.patient_id).where(Permission.user_id == uid)
        rows, reviews = defaultdict(list), {}
        for a in s.scalars(select(Assessment).where(Assessment.patient_id.in_(mine))):
            rows[a.patient_id].append(a)
        for r in s.scalars(select(Review).join(Assessment).where(Assessment.patient_id.in_(mine)).order_by(Review.id)):
            reviews[r.assessment_id] = r.decision
        patients = s.scalars(select(Patient).where(Patient.id.in_(mine)).order_by(Patient.id)).all()
        flagged = []
        for p in patients:
            warnings = analyze(rows[p.id], p.birth_date, reviews=reviews)["warnings"]
            open_count = sum(w["record_id"] not in reviews for w in warnings)
            if open_count:
                flagged.append({"id": p.id, "code": p.code, "warnings": open_count})
        count = lambda query: s.scalar(select(func.count()).select_from(query.subquery()))
        runs = s.scalars(select(AgentRun).where(AgentRun.patient_id.in_(mine)).order_by(AgentRun.id.desc()).limit(5))
        codes = {p.id: p.code for p in patients}
        return {"patients": len(patients), "synthetic_patients": sum(p.synthetic for p in patients),
                "assessments": sum(map(len, rows.values())), "patients_needing_review": len(flagged),
                "pending_facts": count(select(Fact.id).join(Document).where(Document.patient_id.in_(mine), Fact.status == "pending")),
                "documents": count(select(Document.id).where(Document.patient_id.in_(mine))),
                "scans": count(select(Scan.id).where(Scan.patient_id.in_(mine))),
                "review_queue": flagged[:10],
                "recent_runs": [{"id": r.id, "patient": codes[r.patient_id], "operation": r.operation, "status": r.status} for r in runs]}

    @router.get("/patients/{pid}/report")
    def report(pid: int, uid=Depends(current_user), s=Depends(db)):
        require_patient(s, uid, pid, "export_report")
        p, data = s.get(Patient, pid), load_analysis(pid)
        lines = [f"# Patient journey report: {p.code}", "", f"> {disclaimer}", "",
                 f"Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. "
                 + ("**Synthetic record.**" if p.synthetic else ""), "", "## Change over time", ""]
        lines += [f"- {c['instrument']} {c['version']}: {c['direction']} ({c['delta']:+g} over {c['days']} days; "
                  f"records {c['evidence'][0]} and {c['evidence'][1]})" for c in data["changes"]] or ["Not enough comparable records."]
        lines += ["", "## Warnings", ""]
        lines += [f"- Record {w['record_id']}: {w['type'].replace('_', ' ')}" for w in data["warnings"]] or ["None."]
        lines += ["", "## Records", "", "| ID | Date | Instrument | Score | Review status | Source |", "|---|---|---|---|---|---|"]
        lines += [f"| {e['record_id']} | {e['date']} | {e['instrument']} {e['version']} | {e['score']:g} | "
                  f"{e['status'].replace('_', ' ')} | {e['source']} |" for e in data["events"]]
        lines += ["", "## Visits and medications", ""]
        lines += [f"- {h['date']}: {h['kind']}, {' '.join(h['text'].split())} ({h['origin']})"
                  for h in history_events(s, pid)] or ["None recorded."]
        return {"filename": f"{p.code}-report.md", "markdown": re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", r"\3-\2-\1", "\n".join(lines)) + "\n"}

    return router
