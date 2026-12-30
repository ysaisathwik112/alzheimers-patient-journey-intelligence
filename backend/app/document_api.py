import hashlib
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from .documents import caution, extract, read_text
from .search import rank
from .llm import get_provider
from .rag import answer
from .consent import has_consent
from .library import library_passages
from .models import Assessment, AuditLog, Clinician, Document, Fact, Patient

MAX_BYTES = 2_000_000

class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)

def passages_for(s, pid: int) -> list[dict]:
    """Only this patient's documents. Call after the permission check."""
    return [{"document_id": d.id, "file": d.filename, "line": n, "text": line.strip()[:500]}
            for d in s.scalars(select(Document).where(Document.patient_id == pid))
            for n, line in enumerate(read_text(d.filename, d.content).splitlines(), 1) if line.strip()]

def build_router(db, current_user, require_patient) -> APIRouter:
    router = APIRouter(prefix="/api/v1/patients/{pid}")

    @router.post("/documents", status_code=201)
    def upload(pid: int, file: UploadFile, uid=Depends(current_user), s=Depends(db)):
        require_patient(s, uid, pid, "upload_document")
        data = file.file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "File is larger than 2 MB")
        digest = hashlib.sha256(data).hexdigest()
        if s.scalar(select(Document.id).where(Document.patient_id == pid, Document.sha256 == digest)):
            raise HTTPException(409, "This document was already uploaded")
        try:
            text = read_text(file.filename or "", data)
        except Exception:
            raise HTTPException(422, "Could not read file. Use UTF-8 TXT, PDF, DOCX, PNG or JPG")
        if not text.strip():
            raise HTTPException(422, "No readable text found")
        doc = Document(patient_id=pid, user_id=uid, filename=(file.filename or "")[:200], sha256=digest, content=data)
        s.add(doc); s.flush()
        facts, skipped = extract(text)
        s.add_all(Fact(document_id=doc.id, **f) for f in facts)
        s.commit()
        return {"document_id": doc.id, "proposed": len(facts), "unparsed_lines": skipped}

    @router.get("/search")
    def search(pid: int, q: str = Query(min_length=2, max_length=200), uid=Depends(current_user), s=Depends(db)):
        require_patient(s, uid, pid, "search_documents")  # access is checked before any text is read
        return {"results": rank(q, passages_for(s, pid)), "note": "Unverified document text, matched by keyword"}

    @router.post("/ask")
    def ask(pid: int, body: Question, uid=Depends(current_user), s=Depends(db), provider=Depends(get_provider)):
        require_patient(s, uid, pid, "ask_documents")
        if not s.get(Patient, pid).synthetic:
            raise HTTPException(403, "Only synthetic records may be sent to an external model")
        if not has_consent(s, pid, "external_ai"):
            raise HTTPException(403, "No recorded consent to send this record to an external AI model")
        try:
            out = answer(body.question, passages_for(s, pid), provider, library_passages(s, body.question))
        except Exception:
            raise HTTPException(502, "The model request failed or returned an unreadable answer")
        return {**out, "note": "AI-generated from unverified patient documents and library text. Check each cited line."}

    @router.get("/facts")
    def pending(pid: int, uid=Depends(current_user), s=Depends(db)):
        require_patient(s, uid, pid, "read_facts")
        q = select(Fact, Document.filename).join(Document).where(Document.patient_id == pid, Fact.status == "pending")
        return [{"id": f.id, "file": name, "line": f.line, "snippet": f.snippet, "instrument": f.instrument,
                 "version": f.version, "score": f.score, "date": f.administered, "caution": caution(f.snippet)} for f, name in s.execute(q.order_by(Fact.id))]

    class Decision(BaseModel):
        decision: Literal["accept", "reject"]

    @router.post("/facts/{fid}")
    def decide(pid: int, fid: int, body: Decision, uid=Depends(current_user), s=Depends(db)):
        require_patient(s, uid, pid, "review_fact")
        if not s.get(Clinician, uid):
            s.add(AuditLog(user_id=uid, action="review_denied_role", patient_id=pid, allowed=False))
            s.commit()
            raise HTTPException(403, "Clinician role required")
        fact = s.get(Fact, fid)
        if not fact or s.get(Document, fact.document_id).patient_id != pid:
            raise HTTPException(404, "Fact not found")
        status = "accepted" if body.decision == "accept" else "rejected"
        claimed = s.execute(update(Fact).where(Fact.id == fid, Fact.status == "pending")
                            .values(status=status, reviewed_by=uid)).rowcount
        if not claimed:
            raise HTTPException(409, "Already reviewed")
        if status == "accepted":
            s.add(Assessment(patient_id=pid, instrument=fact.instrument, version=fact.version, score=fact.score,
                             administered=fact.administered, status="clinician_confirmed",
                             source=f"document:{fact.document_id}:line{fact.line}"))
        s.commit()
        return {"status": status}

    return router
