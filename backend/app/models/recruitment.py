from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Candidate(Base):
    __tablename__ = "candidates"
    __table_args__ = (UniqueConstraint("email", name="uq_candidates_email"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    applications = relationship("Application", back_populates="candidate", cascade="all, delete-orphan")


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("candidate_id", "job_id", name="uq_application_candidate_job"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(40), default="APPLIED", nullable=False, index=True)
    processing_status: Mapped[str] = mapped_column(String(40), default="PENDING", nullable=False, index=True)
    resume_file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    resume_s3_key: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    resume_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    identity_photo_s3_key: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    identity_verification_consented: Mapped[bool] = mapped_column(default=False, nullable=False)
    identity_verification_consent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    candidate_reported_experience: Mapped[str | None] = mapped_column(String(120), nullable=True)
    work_preferences: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    receipt_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True, index=True)
    receipt_token_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    candidate = relationship("Candidate", back_populates="applications")
    job = relationship("Job")
    ats_results = relationship("ATSResult", back_populates="application", cascade="all, delete-orphan")
    events = relationship("ApplicationEvent", back_populates="application", cascade="all, delete-orphan")


class ATSResult(Base):
    __tablename__ = "ats_results"
    __table_args__ = (Index("uq_ats_results_result_identity", "result_identity", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    screening_status: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    coverage_weight_pct: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    scoring_version: Mapped[str] = mapped_column(String(20), nullable=False)
    config_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    result_identity: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resume_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    config_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    jd_role: Mapped[str | None] = mapped_column(String(80), nullable=True)
    jd_version_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    jd_content_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    applicable_weight_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    human_review_required: Mapped[bool] = mapped_column(default=True, nullable=False)
    recommendation: Mapped[str | None] = mapped_column(String(160), nullable=True)
    result_s3_key: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    category_scores: Mapped[dict] = mapped_column(JSON, nullable=False)
    matched_skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    missing_skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    evidence: Mapped[dict] = mapped_column(JSON, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    application = relationship("Application", back_populates="ats_results")


class ApplicationEvent(Base):
    __tablename__ = "application_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    application = relationship("Application", back_populates="events")
