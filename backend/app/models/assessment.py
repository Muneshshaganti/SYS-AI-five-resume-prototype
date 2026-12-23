
from datetime import datetime

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String,
    Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class AssessmentBlueprint(Base):
    __tablename__ = "assessment_blueprints"
    __table_args__ = (
        Index("ix_assessment_blueprints_job_status", "job_id", "status"),
        UniqueConstraint("job_id", "title", "version", name="uq_assessment_blueprint_job_title_version"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    passing_score: Mapped[float] = mapped_column(Float, nullable=False, default=70.0)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="DRAFT", index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    sections = relationship("AssessmentSection", back_populates="blueprint", cascade="all, delete-orphan", order_by="AssessmentSection.position")
    job = relationship("Job")


class AssessmentSection(Base):
    __tablename__ = "assessment_sections"
    __table_args__ = (UniqueConstraint("blueprint_id", "position", name="uq_assessment_section_position"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    blueprint_id: Mapped[int] = mapped_column(ForeignKey("assessment_blueprints.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    blueprint = relationship("AssessmentBlueprint", back_populates="sections")
    questions = relationship("AssessmentQuestion", back_populates="section", cascade="all, delete-orphan", order_by="AssessmentQuestion.id")


class AssessmentQuestion(Base):
    __tablename__ = "assessment_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    section_id: Mapped[int] = mapped_column(ForeignKey("assessment_sections.id", ondelete="CASCADE"), nullable=False, index=True)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    question_type: Mapped[str] = mapped_column(String(40), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(30), nullable=False, default="Medium")
    marks: Mapped[float] = mapped_column(Float, nullable=False, default=1)
    options: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    answer_key: Mapped[dict | list | str | None] = mapped_column(JSON, nullable=True)
    rubric: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    test_cases: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    source: Mapped[str] = mapped_column(String(30), nullable=False, default="MANUAL")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    section = relationship("AssessmentSection", back_populates="questions")
    versions = relationship("AssessmentQuestionVersion", back_populates="question", cascade="all, delete-orphan")


class AssessmentQuestionVersion(Base):
    __tablename__ = "assessment_question_versions"
    __table_args__ = (UniqueConstraint("question_id", "version_number", name="uq_assessment_question_version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("assessment_questions.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    changed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    question = relationship("AssessmentQuestion", back_populates="versions")


class AssessmentInvitation(Base):
    __tablename__ = "assessment_invitations"
    __table_args__ = (
        UniqueConstraint("application_id", "blueprint_id", name="uq_assessment_invitation_application_blueprint"),
        Index("ix_assessment_invitations_status_expiry", "status", "expires_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    blueprint_id: Mapped[int] = mapped_column(ForeignKey("assessment_blueprints.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="PENDING", index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    consented_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Optional browser telemetry consent
    proctoring_consented_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    proctoring_consent_version: Mapped[str | None] = mapped_column(String(40), nullable=True)

    # Separate webcam consent
    webcam_consented_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    webcam_consent_version: Mapped[str | None] = mapped_column(String(40), nullable=True)

    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    application = relationship("Application")
    blueprint = relationship("AssessmentBlueprint")
    attempt = relationship("AssessmentAttempt", back_populates="invitation", uselist=False, cascade="all, delete-orphan")
    notifications = relationship("NotificationDelivery", back_populates="invitation", cascade="all, delete-orphan")


class AssessmentAttempt(Base):
    __tablename__ = "assessment_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invitation_id: Mapped[int] = mapped_column(ForeignKey("assessment_invitations.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="IN_PROGRESS", index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_saved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    invitation = relationship("AssessmentInvitation", back_populates="attempt")
    answers = relationship("AssessmentAnswer", back_populates="attempt", cascade="all, delete-orphan")
    result = relationship("AssessmentResult", back_populates="attempt", uselist=False, cascade="all, delete-orphan")


class AssessmentAnswer(Base):
    __tablename__ = "assessment_answers"
    __table_args__ = (UniqueConstraint("attempt_id", "question_id", name="uq_assessment_answer_attempt_question"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    attempt_id: Mapped[int] = mapped_column(ForeignKey("assessment_attempts.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("assessment_questions.id", ondelete="CASCADE"), nullable=False, index=True)
    answer_payload: Mapped[dict | list | str | int | float | bool | None] = mapped_column(JSON, nullable=True)
    saved_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    attempt = relationship("AssessmentAttempt", back_populates="answers")
    question = relationship("AssessmentQuestion")


class AssessmentResult(Base):
    __tablename__ = "assessment_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    attempt_id: Mapped[int] = mapped_column(ForeignKey("assessment_attempts.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    auto_score: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    total_marks: Mapped[float] = mapped_column(Float, nullable=False)
    percentage: Mapped[float | None] = mapped_column(Float, nullable=True)
    breakdown: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    requires_hr_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    review_status: Mapped[str] = mapped_column(String(30), nullable=False, default="PENDING")
    hr_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    hr_review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    scoring_version: Mapped[str] = mapped_column(String(40), nullable=False, default="objective-v1")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    attempt = relationship("AssessmentAttempt", back_populates="result")


class NotificationDelivery(Base):
    __tablename__ = "notification_deliveries"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_notification_delivery_idempotency"),
        Index("ix_notification_deliveries_invitation_status", "invitation_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invitation_id: Mapped[int | None] = mapped_column(ForeignKey("assessment_invitations.id", ondelete="CASCADE"), nullable=True, index=True)
    idempotency_key: Mapped[str] = mapped_column(String(96), nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    recipient: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="PENDING", index=True)
    provider_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    delivery_reference: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True, index=True)
    last_provider_status_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    response_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    response_summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    invitation = relationship("AssessmentInvitation", back_populates="notifications")


class NotificationDeliveryEvent(Base):
    __tablename__ = "notification_delivery_events"
    __table_args__ = (
        UniqueConstraint("provider", "provider_event_id", name="uq_notification_delivery_event_provider_id"),
        Index("ix_notification_delivery_events_delivery_id", "delivery_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    delivery_id: Mapped[int] = mapped_column(ForeignKey("notification_deliveries.id", ondelete="CASCADE"), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    provider_event_id: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    summary: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class ProctoringEvent(Base):
    __tablename__ = "proctoring_events"
    __table_args__ = (
        UniqueConstraint("attempt_id", "client_event_id", name="uq_proctoring_event_attempt_client_id"),
        Index("ix_proctoring_events_invitation_id", "invitation_id"),
        Index("ix_proctoring_events_event_type", "event_type"),
        Index("ix_proctoring_events_occurred_at", "occurred_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    attempt_id: Mapped[int] = mapped_column(ForeignKey("assessment_attempts.id", ondelete="CASCADE"), nullable=False, index=True)
    invitation_id: Mapped[int] = mapped_column(ForeignKey("assessment_invitations.id", ondelete="CASCADE"), nullable=False)
    client_event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    event_data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    attempt = relationship("AssessmentAttempt")
    invitation = relationship("AssessmentInvitation")
    review_actions = relationship("ProctoringReviewAction", back_populates="event", cascade="all, delete-orphan", order_by="ProctoringReviewAction.created_at")


class ProctoringReviewAction(Base):
    __tablename__ = "proctoring_review_actions"
    __table_args__ = (Index("ix_proctoring_review_actions_event_id", "event_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("proctoring_events.id", ondelete="CASCADE"), nullable=False)
    reviewer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    event = relationship("ProctoringEvent", back_populates="review_actions")
    reviewer = relationship("User")
