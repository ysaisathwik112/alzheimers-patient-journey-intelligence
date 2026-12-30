import hashlib
from fastapi import APIRouter, Depends, Form, HTTPException, Query, UploadFile
from sqlalchemy import select
from .documents import read_text
from .models import Account, AuditLog, Clinician, Source
from .search import rank

MAX_BYTES = 5_000_000

def chunks(text: str, size: int = 5, step: int = 4):
    """Overlapping windows of non-empty lines, keeping original line numbers."""
    lines = [(n, line.strip()) for n, line in enumerate(text.splitlines(), 1) if line.strip()]
    for i in range(0, len(lines), step):
        part = lines[i:i + size]
        yield {"first_line": part[0][0], "last_line": part[-1][0], "text": " ".join(t for _, t in part)[:1500]}
        if i + size >= len(lines):
            break

def library_passages(s, question: str, limit: int = 20) -> list[dict]:
    """Keyword shortlist, so that only a few passages are sent for embedding."""
    passages = [{"source_id": x.id, "title": x.title, "reference": x.reference, **c}
                for x in s.scalars(select(Source)) for c in chunks(read_text(x.filename, x.content))]
    return rank(question, passages, limit)

def build_library_router(db, current_user) -> APIRouter:
    router = APIRouter(prefix="/api/v1/library")

    @router.post("", status_code=201)
    def add(file: UploadFile, title: str = Form(min_length=3, max_length=200),
            reference: str = Form(min_length=5, max_length=300), permission: str = Form(min_length=3, max_length=200),
            uid=Depends(current_user), s=Depends(db)):
        if not s.get(Clinician, uid) or s.get(Account, uid):
            raise HTTPException(403, "Clinician role required")
        data = file.file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "File is larger than 5 MB")
        digest = hashlib.sha256(data).hexdigest()
        if s.scalar(select(Source.id).where(Source.sha256 == digest)):
            raise HTTPException(409, "This file is already in the library")
        try:
            text = read_text(file.filename or "", data)
        except Exception:
            raise HTTPException(422, "Could not read file. Use UTF-8 TXT, PDF, DOCX, PNG or JPG")
        if not text.strip():
            raise HTTPException(422, "No readable text found")
        source = Source(title=title, reference=reference, permission=permission, filename=(file.filename or "")[:200],
                        sha256=digest, content=data, user_id=uid)
        s.add(source); s.flush()
        s.add(AuditLog(user_id=uid, action="add_library_source", patient_id=None, allowed=True))
        s.commit()
        return {"id": source.id}

    @router.delete("/{source_id}", status_code=204)
    def remove(source_id: int, uid=Depends(current_user), s=Depends(db)):
        if not s.get(Clinician, uid) or s.get(Account, uid):
            raise HTTPException(403, "Clinician role required")
        source = s.get(Source, source_id)
        if not source:
            raise HTTPException(404, "Source not found")
        s.delete(source)
        s.add(AuditLog(user_id=uid, action=f"remove_library_source:{source_id}", patient_id=None, allowed=True))
        s.commit()

    @router.get("/search")
    def search(q: str = Query(min_length=2, max_length=200), uid=Depends(current_user), s=Depends(db)):
        return {"results": library_passages(s, q, 5), "note": "General literature. It says nothing about a specific patient."}

    return router
