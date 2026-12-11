
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True, autoincrement=True
    )

    job_code: Mapped[str | None] = mapped_column(
        String(20), unique=True, nullable=True, index=True
    )

    role_code: Mapped[str | None] = mapped_column(
        String(100), unique=True, nullable=True, index=True
    )

    title: Mapped[str] = mapped_column(String(150), nullable=False)
    department: Mapped[str] = mapped_column(String(100), nullable=False)

    location: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )

    employment_type: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )

    experience_min: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )

    experience_max: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )

    salary_min: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )

    salary_max: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )

    description: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    education: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    skills: Mapped[list | None] = mapped_column(
        JSON, nullable=True
    )

    # Structured JD requirements
    preferred_skills: Mapped[list | None] = mapped_column(
        JSON, nullable=True
    )

    required_certifications: Mapped[list | None] = mapped_column(
        JSON, nullable=True
    )

    responsibilities: Mapped[list | None] = mapped_column(
        JSON, nullable=True
    )

    work_mode: Mapped[str | None] = mapped_column(
        String(30), nullable=True
    )

    # ATS configuration from origin/main
    ats_config: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(30), default="draft", nullable=False
    )

    created_by: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow
    )
