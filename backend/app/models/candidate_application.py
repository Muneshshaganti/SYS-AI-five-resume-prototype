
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

    # Actual Lambda processing failure reason
    processing_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    # Reference to screening result
    screening_result_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    # Processing timestamps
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
