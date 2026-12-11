"""Persist interview scheduling and scorecard audit metadata.

Revision ID: f4a6c9d21b70
Revises: e48d9a2f6c31
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f4a6c9d21b70"
down_revision: Union[str, Sequence[str], None] = "e48d9a2f6c31"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "interviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("applications.id", ondelete="CASCADE"), nullable=False),
        sa.Column("interviewer_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("interview_type", sa.String(40), nullable=False, server_default="TECHNICAL"),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("meeting_url", sa.String(1000), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="SCHEDULED"),
        sa.Column("overall_score", sa.Float(), nullable=True),
        sa.Column("recommendation", sa.String(20), nullable=True),
        sa.Column("strengths", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.Column("scorecard_notes", sa.Text(), nullable=True),
        sa.Column("scorecard_submitted_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("scorecard_submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_interviews_application_id", "interviews", ["application_id"])
    op.create_index("ix_interviews_interviewer_id", "interviews", ["interviewer_id"])
    op.create_index("ix_interviews_scheduled_at", "interviews", ["scheduled_at"])
    op.create_index("ix_interviews_status", "interviews", ["status"])


def downgrade() -> None:
    op.drop_table("interviews")
