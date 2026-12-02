from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ATSScreeningResult(Base):

    __tablename__ = "ats_screening_results"

    id: Mapped[str] = mapped_column(
        String(100),
        primary_key=True,
        index=True
    )

    application_id: Mapped[int] = mapped_column(
        ForeignKey("candidate_applications.id"),
        nullable=False,
        index=True
    )

    ats_config_id: Mapped[int] = mapped_column(
        ForeignKey("ats_configurations.id"),
        nullable=False
    )

    role: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True
    )

    # Final ATS score out of 100
    final_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    # Approved HR shortlist threshold
    minimum_threshold: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    # SHORTLISTED / NOT_SHORTLISTED / MANUAL_REVIEW
    screening_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        index=True
    )

    requires_hr_review: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    # Category-wise scores and weighted contributions
    score_breakdown: Mapped[dict] = mapped_column(
        JSON,
        nullable=False
    )

    # Matched and missing skills
    matched_skills: Mapped[list] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )

    missing_skills: Mapped[list] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )