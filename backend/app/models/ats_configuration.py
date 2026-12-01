
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Integer,
    String,
    Float,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ATSConfiguration(Base):
    __tablename__ = "ats_configurations"

    __table_args__ = (
        UniqueConstraint(
            "role",
            "version_number",
            name="uq_ats_role_version"
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True, autoincrement=True
    )

    role: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True
    )

    version_number: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    technical_skills: Mapped[float] = mapped_column(Float, nullable=False)
    experience: Mapped[float] = mapped_column(Float, nullable=False)
    education: Mapped[float] = mapped_column(Float, nullable=False)
    projects: Mapped[float] = mapped_column(Float, nullable=False)
    additional_requirements: Mapped[float] = mapped_column(Float, nullable=False)
    location_suitability: Mapped[float] = mapped_column(Float, nullable=False)

    minimum_threshold: Mapped[float] = mapped_column(
        Float, nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30), default="draft", nullable=False
    )

    created_by: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False
    )

    approved_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
