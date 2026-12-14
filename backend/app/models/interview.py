from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Interview(Base):
    __tablename__ = "interviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    interviewer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    interview_type: Mapped[str] = mapped_column(String(40), nullable=False, default="TECHNICAL")
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    meeting_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    calendar_provider: Mapped[str | None] = mapped_column(String(40), nullable=True)
    calendar_event_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    calendar_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    calendar_last_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="SCHEDULED", index=True)
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    recommendation: Mapped[str | None] = mapped_column(String(20), nullable=True)
    strengths: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    scorecard_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    scorecard_submitted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    scorecard_submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    application = relationship("Application")
    interviewer = relationship("User", foreign_keys=[interviewer_id])
    creator = relationship("User", foreign_keys=[created_by])
    scorecard_submitter = relationship("User", foreign_keys=[scorecard_submitted_by])
