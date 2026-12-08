"""Persist assessment blueprints, invitations, attempts, answers, results and notifications.

Revision ID: d710ac2b93f1
Revises: c41c2d950f3a
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d710ac2b93f1"
down_revision: Union[str, Sequence[str], None] = "c41c2d950f3a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("applications", sa.Column("receipt_token_hash", sa.String(length=64), nullable=True))
    op.create_index("ix_applications_receipt_token_hash", "applications", ["receipt_token_hash"], unique=True)

    op.create_table(
        "assessment_blueprints",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("job_id", sa.Integer(), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("passing_score", sa.Float(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("job_id", "title", "version", name="uq_assessment_blueprint_job_title_version"),
    )
    op.create_index("ix_assessment_blueprints_job_id", "assessment_blueprints", ["job_id"])
    op.create_index("ix_assessment_blueprints_job_status", "assessment_blueprints", ["job_id", "status"])
    op.create_index("ix_assessment_blueprints_status", "assessment_blueprints", ["status"])

    op.create_table(
        "assessment_sections",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("blueprint_id", sa.Integer(), sa.ForeignKey("assessment_blueprints.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("blueprint_id", "position", name="uq_assessment_section_position"),
    )
    op.create_index("ix_assessment_sections_blueprint_id", "assessment_sections", ["blueprint_id"])

    op.create_table(
        "assessment_questions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("section_id", sa.Integer(), sa.ForeignKey("assessment_sections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("question_type", sa.String(40), nullable=False),
        sa.Column("difficulty", sa.String(30), nullable=False),
        sa.Column("marks", sa.Float(), nullable=False),
        sa.Column("options", sa.JSON(), nullable=False),
        sa.Column("answer_key", sa.JSON(), nullable=True),
        sa.Column("rubric", sa.JSON(), nullable=True),
        sa.Column("source", sa.String(30), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_assessment_questions_section_id", "assessment_questions", ["section_id"])

    op.create_table(
        "assessment_question_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("question_id", sa.Integer(), sa.ForeignKey("assessment_questions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("changed_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("question_id", "version_number", name="uq_assessment_question_version"),
    )
    op.create_index("ix_assessment_question_versions_question_id", "assessment_question_versions", ["question_id"])

    op.create_table(
        "assessment_invitations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("applications.id", ondelete="CASCADE"), nullable=False),
        sa.Column("blueprint_id", sa.Integer(), sa.ForeignKey("assessment_blueprints.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("consented_at", sa.DateTime(), nullable=True),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("application_id", "blueprint_id", name="uq_assessment_invitation_application_blueprint"),
    )
    op.create_index("ix_assessment_invitations_application_id", "assessment_invitations", ["application_id"])
    op.create_index("ix_assessment_invitations_blueprint_id", "assessment_invitations", ["blueprint_id"])
    op.create_index("ix_assessment_invitations_token_hash", "assessment_invitations", ["token_hash"])
    op.create_index("ix_assessment_invitations_status", "assessment_invitations", ["status"])
    op.create_index("ix_assessment_invitations_status_expiry", "assessment_invitations", ["status", "expires_at"])

    op.create_table(
        "assessment_attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("invitation_id", sa.Integer(), sa.ForeignKey("assessment_invitations.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(), nullable=True),
        sa.Column("last_saved_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_assessment_attempts_invitation_id", "assessment_attempts", ["invitation_id"])
    op.create_index("ix_assessment_attempts_status", "assessment_attempts", ["status"])

    op.create_table(
        "assessment_answers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("attempt_id", sa.Integer(), sa.ForeignKey("assessment_attempts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("question_id", sa.Integer(), sa.ForeignKey("assessment_questions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("answer_payload", sa.JSON(), nullable=True),
        sa.Column("saved_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("attempt_id", "question_id", name="uq_assessment_answer_attempt_question"),
    )
    op.create_index("ix_assessment_answers_attempt_id", "assessment_answers", ["attempt_id"])
    op.create_index("ix_assessment_answers_question_id", "assessment_answers", ["question_id"])

    op.create_table(
        "assessment_results",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("attempt_id", sa.Integer(), sa.ForeignKey("assessment_attempts.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("auto_score", sa.Float(), nullable=False),
        sa.Column("total_marks", sa.Float(), nullable=False),
        sa.Column("percentage", sa.Float(), nullable=True),
        sa.Column("breakdown", sa.JSON(), nullable=False),
        sa.Column("requires_hr_review", sa.Boolean(), nullable=False),
        sa.Column("review_status", sa.String(30), nullable=False),
        sa.Column("hr_score", sa.Float(), nullable=True),
        sa.Column("hr_review_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
        sa.Column("scoring_version", sa.String(40), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_assessment_results_attempt_id", "assessment_results", ["attempt_id"])

    op.create_table(
        "notification_deliveries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("invitation_id", sa.Integer(), sa.ForeignKey("assessment_invitations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("idempotency_key", sa.String(96), nullable=False, unique=True),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("recipient", sa.String(255), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("provider_message_id", sa.String(255), nullable=True),
        sa.Column("response_code", sa.String(40), nullable=True),
        sa.Column("response_summary", sa.String(500), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_notification_deliveries_invitation_id", "notification_deliveries", ["invitation_id"])
    op.create_index("ix_notification_deliveries_status", "notification_deliveries", ["status"])
    op.create_index("ix_notification_deliveries_invitation_status", "notification_deliveries", ["invitation_id", "status"])


def downgrade() -> None:
    op.drop_table("notification_deliveries")
    op.drop_table("assessment_results")
    op.drop_table("assessment_answers")
    op.drop_table("assessment_attempts")
    op.drop_table("assessment_invitations")
    op.drop_table("assessment_question_versions")
    op.drop_table("assessment_questions")
    op.drop_table("assessment_sections")
    op.drop_table("assessment_blueprints")
    op.drop_index("ix_applications_receipt_token_hash", table_name="applications")
    op.drop_column("applications", "receipt_token_hash")
