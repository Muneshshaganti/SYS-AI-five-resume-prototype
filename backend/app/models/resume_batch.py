
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ResumeBatch(Base):
    __tablename__ = "resume_batches"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )

    batch_reference: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False, index=True
    )

    role: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True
    )

    total_files: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30), default="uploaded", nullable=False
    )

    # NULL for public candidate applications
    # HR uploads will continue storing the HR user ID
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
