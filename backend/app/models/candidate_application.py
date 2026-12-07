
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    BigInteger,
    String,
    Text
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class CandidateApplication(Base):

    __tablename__ = "candidate_applications"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    application_reference: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True
    )

    # Selected job from the candidate portal
    # Nullable temporarily to support existing application records
    job_id: Mapped[int | None] = mapped_column(
        ForeignKey("jobs.id"),
        nullable=True,
        index=True
    )

    batch_id: Mapped[int] = mapped_column(
        ForeignKey("resume_batches.id"),
        nullable=False,
        index=True
    )

    role: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True
    )

    candidate_name: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True
    )

    email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        index=True
    )

    phone: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True
    )

    # Candidate details
    location: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True
    )

    experience: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    # Resume information
    resume_s3_key: Mapped[str] = mapped_column(
        String(500),
        nullable=False
    )

    resume_file_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    resume_mime_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    resume_file_size: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False
    )

    resume_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True
    )

    # Reference photo information
    photo_s3_key: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    photo_file_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    photo_mime_type: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    photo_file_size: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True
    )

    # Identity verification consent
    consent_obtained: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    consent_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    # Existing application status
    status: Mapped[str] = mapped_column(
        String(30),
        default="uploaded",
        nullable=False
    )

    # AWS resume processing status
    processing_status: Mapped[str] = mapped_column(
        String(30),
        default="UPLOADED",
        nullable=False,
        index=True
    )

    processing_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    screening_result_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    processing_started_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    processing_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )
