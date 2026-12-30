import os
from datetime import date, datetime, timezone
from sqlalchemy import JSON, ForeignKey, UniqueConstraint, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

engine = create_engine(os.getenv("DATABASE_URL", "sqlite:///./apji.db"))
Session = sessionmaker(engine)

class Base(DeclarativeBase): pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]

class Patient(Base):
    __tablename__ = "patients"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(unique=True)
    birth_date: Mapped[date]
    synthetic: Mapped[bool] = mapped_column(default=True)

class Permission(Base):
    __tablename__ = "patient_permissions"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), primary_key=True)

class Assessment(Base):
    __tablename__ = "assessments"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    instrument: Mapped[str]
    version: Mapped[str]
    score: Mapped[float]
    administered: Mapped[date]
    source: Mapped[str]
    status: Mapped[str] = mapped_column(default="unverified")

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))
    user_id: Mapped[int]
    action: Mapped[str]
    patient_id: Mapped[int | None]
    allowed: Mapped[bool]

class AgentRun(Base):
    __tablename__ = "agent_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    operation: Mapped[str]
    status: Mapped[str]
    result: Mapped[dict] = mapped_column(JSON)
    at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))

class AgentEvent(Base):
    __tablename__ = "agent_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("agent_runs.id"), index=True)
    agent: Mapped[str]
    tool: Mapped[str]
    status: Mapped[str]
    attempts: Mapped[int]
    duration_ms: Mapped[float]
    evidence: Mapped[list] = mapped_column(JSON)

class Clinician(Base):
    __tablename__ = "clinicians"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)

class Review(Base):
    """Append-only: the latest decision applies; the assessment row is never edited."""
    __tablename__ = "review_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    decision: Mapped[str]
    reason: Mapped[str]
    at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))

class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (UniqueConstraint("patient_id", "sha256"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    filename: Mapped[str]
    sha256: Mapped[str]
    content: Mapped[bytes]
    at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))

class Fact(Base):
    __tablename__ = "extracted_facts"
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    instrument: Mapped[str]
    version: Mapped[str]
    score: Mapped[float]
    administered: Mapped[date]
    line: Mapped[int]
    snippet: Mapped[str]
    status: Mapped[str] = mapped_column(default="pending")
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

class Prediction(Base):
    __tablename__ = "model_predictions"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    model_sha256: Mapped[str]
    inputs: Mapped[dict] = mapped_column(JSON)
    score: Mapped[float]
    at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))

class Scan(Base):
    __tablename__ = "mri_scans"
    __table_args__ = (UniqueConstraint("patient_id", "sha256"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    scan_date: Mapped[date]
    sha256: Mapped[str]
    qc: Mapped[dict] = mapped_column(JSON)
    at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))

class Source(Base):
    """General research or guideline text. Never linked to a patient."""
    __tablename__ = "knowledge_sources"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    reference: Mapped[str]
    permission: Mapped[str]
    filename: Mapped[str]
    sha256: Mapped[str] = mapped_column(unique=True)
    content: Mapped[bytes]
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))

class Visit(Base):
    __tablename__ = "visits"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    on: Mapped[date]
    note: Mapped[str]
    origin: Mapped[str]

class Medication(Base):
    __tablename__ = "medications"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    name: Mapped[str]
    start: Mapped[date]
    end: Mapped[date | None]
    origin: Mapped[str]

class Consent(Base):
    """Append-only; the latest entry per purpose applies."""
    __tablename__ = "consents"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    purpose: Mapped[str]
    granted: Mapped[bool]
    note: Mapped[str]
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))

class Account(Base):
    """Marks a self-registered user."""
    __tablename__ = "accounts"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    via: Mapped[str]

class AuthCode(Base):
    __tablename__ = "auth_codes"
    username: Mapped[str] = mapped_column(primary_key=True)
    digest: Mapped[str]
    expires: Mapped[float]
    tries: Mapped[int] = mapped_column(default=0)
