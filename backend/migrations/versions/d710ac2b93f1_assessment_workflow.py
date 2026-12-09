"""Persist and reconcile assessment workflow tables.

Revision ID: d710ac2b93f1
Revises: f2d3a1c4b809
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d710ac2b93f1"
down_revision: Union[str, Sequence[str], None] = "f2d3a1c4b809"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


ASSESSMENT_TABLES = (
    "assessment_blueprints",
    "assessment_sections",
    "assessment_questions",
    "assessment_question_versions",
    "assessment_invitations",
    "assessment_attempts",
    "assessment_answers",
    "assessment_results",
    "notification_deliveries",
)


def _inspector():
    return sa.inspect(op.get_bind())


def _has_table(table: str) -> bool:
    return _inspector().has_table(table)


def _columns(table: str) -> set[str]:
    return {item["name"] for item in _inspector().get_columns(table)}


def _rename_column(table: str, old: str, new: str) -> None:
    cols = _columns(table)
    if old in cols and new not in cols:
        op.alter_column(table, old, new_column_name=new)


def _ensure_column(
    table: str,
    name: str,
    column_type,
    *,
    nullable: bool = True,
    server_default=None,
) -> None:
    if name not in _columns(table):
        op.add_column(
            table,
            sa.Column(name, column_type, nullable=nullable, server_default=server_default),
        )


def _set_default(table: str, column: str, value) -> None:
    if column in _columns(table):
        op.alter_column(table, column, server_default=value)


def _set_not_null_if_safe(table: str, column: str) -> None:
    if column not in _columns(table):
        raise RuntimeError(f"Cannot make {table}.{column} required: column is absent.")
    bind = op.get_bind()
    has_null = bind.execute(
        sa.text(f'SELECT 1 FROM "{table}" WHERE "{column}" IS NULL LIMIT 1')
    ).first()
    if has_null:
        raise RuntimeError(
            f"Cannot safely make {table}.{column} NOT NULL: existing rows contain NULL. "
            "Resolve those records explicitly before upgrading."
        )
    op.alter_column(table, column, nullable=False)


def _ensure_index(table: str, name: str, columns: list[str], *, unique: bool = False) -> None:
    existing = {item["name"] for item in _inspector().get_indexes(table)}
    if name not in existing:
        op.create_index(name, table, columns, unique=unique)


def _ensure_unique(table: str, name: str, columns: list[str]) -> None:
    inspector = _inspector()
    expected = frozenset(columns)

    # A UNIQUE key is equivalent regardless of column order. PostgreSQL also
    # permits standalone unique indexes, so check both catalog representations
    # before adding another index-backed constraint.
    constraints = inspector.get_unique_constraints(table)
    has_constraint = any(
        frozenset(item.get("column_names") or ()) == expected
        for item in constraints
    )
    indexes = inspector.get_indexes(table)
    has_unique_index = any(
        item.get("unique")
        and frozenset(item.get("column_names") or ()) == expected
        for item in indexes
    )

    if not has_constraint and not has_unique_index:
        op.create_unique_constraint(name, table, columns)


def _reconcile_existing_assessment_schema() -> None:
    """Bring the pre-existing empty/legacy assessment schema forward without dropping it."""
    # Blueprints: retain approval/publishing metadata and old version_number safely.
    _ensure_column("assessment_blueprints", "version", sa.Integer(), nullable=True)
    op.execute(sa.text(
        "UPDATE assessment_blueprints SET version = 1 WHERE version IS NULL"
    ))
    _set_default("assessment_blueprints", "version", sa.text("1"))
    _set_not_null_if_safe("assessment_blueprints", "version")
    _ensure_column("assessment_blueprints", "version_number", sa.Integer(), nullable=False, server_default=sa.text("1"))
    _set_default("assessment_blueprints", "version_number", sa.text("1"))
    _set_not_null_if_safe("assessment_blueprints", "created_by")

    # Sections: the former UI used title/instructions for name/description.
    _rename_column("assessment_sections", "title", "name")
    _rename_column("assessment_sections", "instructions", "description")
    _ensure_column("assessment_sections", "duration_minutes", sa.Integer(), nullable=True)
    _set_default("assessment_sections", "is_active", sa.text("true"))

    # Questions: retain the old text rubric and create the new structured JSON field.
    _rename_column("assessment_questions", "prompt", "question_text")
    _rename_column("assessment_questions", "points", "marks")
    _rename_column("assessment_questions", "choices", "options")
    _rename_column("assessment_questions", "is_active", "active")
    _ensure_column("assessment_questions", "rubric", sa.JSON(), nullable=True)
    _ensure_column("assessment_questions", "source", sa.String(30), nullable=False, server_default=sa.text("'MANUAL'"))
    _ensure_column("assessment_questions", "version", sa.Integer(), nullable=False, server_default=sa.text("1"))
    _set_default("assessment_questions", "position", sa.text("0"))
    _set_default("assessment_questions", "review_status", sa.text("'PENDING'"))

    # Question versions: created_by and changed_by describe the same actor reference.
    _rename_column("assessment_question_versions", "created_by", "changed_by")

    # Invitations: retain candidate/token delivery metadata from the older schema.
    _rename_column("assessment_invitations", "invited_by", "created_by")
    _ensure_column("assessment_invitations", "sent_at", sa.DateTime(), nullable=True)
    # candidate_id is derivable through applications and is not populated by the current ORM.
    if "candidate_id" in _columns("assessment_invitations"):
        op.alter_column("assessment_invitations", "candidate_id", nullable=True)
    _set_default("assessment_invitations", "token_generation", sa.text("1"))
    _set_default("assessment_invitations", "channel", sa.text("'EMAIL'"))
    _set_not_null_if_safe("assessment_invitations", "created_by")

    # Attempts: attempt_number belongs to the legacy schema; default it for ORM inserts.
    _ensure_column("assessment_attempts", "last_saved_at", sa.DateTime(), nullable=True)
    _set_default("assessment_attempts", "attempt_number", sa.text("1"))
    if "created_at" in _columns("assessment_attempts"):
        _set_default("assessment_attempts", "created_at", sa.text("CURRENT_TIMESTAMP"))

    # Answers use answer_payload in the current service layer.
    _rename_column("assessment_answers", "answer_value", "answer_payload")

    # Results: rename equivalent legacy fields; keep historical AI/diagnostic columns.
    _rename_column("assessment_results", "objective_points_earned", "auto_score")
    _rename_column("assessment_results", "total_points_possible", "total_marks")
    _rename_column("assessment_results", "score_percentage", "percentage")
    _rename_column("assessment_results", "manual_review_required", "requires_hr_review")
    _rename_column("assessment_results", "review_notes", "hr_review_notes")
    _ensure_column("assessment_results", "auto_score", sa.Float(), nullable=False, server_default=sa.text("0"))
    _ensure_column("assessment_results", "total_marks", sa.Float(), nullable=False, server_default=sa.text("0"))
    _ensure_column("assessment_results", "percentage", sa.Float(), nullable=True)
    _ensure_column("assessment_results", "requires_hr_review", sa.Boolean(), nullable=False, server_default=sa.text("true"))
    _ensure_column("assessment_results", "review_status", sa.String(30), nullable=False, server_default=sa.text("'PENDING'"))
    _ensure_column("assessment_results", "hr_score", sa.Float(), nullable=True)
    _ensure_column("assessment_results", "hr_review_notes", sa.Text(), nullable=True)
    _ensure_column("assessment_results", "scoring_version", sa.String(40), nullable=False, server_default=sa.text("'objective-v1'"))
    _set_default("assessment_results", "result_status", sa.text("'PENDING'"))
    _set_default("assessment_results", "objective_points_possible", sa.text("0"))
    _set_default("assessment_results", "ai_evaluation", sa.text("'{}'::json"))

    # Notification delivery: defaults satisfy legacy required metadata not represented by ORM.
    _ensure_column("notification_deliveries", "recipient", sa.String(255), nullable=True)
    _ensure_column("notification_deliveries", "response_code", sa.String(40), nullable=True)
    _ensure_column("notification_deliveries", "response_summary", sa.String(500), nullable=True)
    _ensure_column("notification_deliveries", "updated_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP"))
    _set_default("notification_deliveries", "token_generation", sa.text("1"))
    _set_default("notification_deliveries", "provider_response", sa.text("'{}'::json"))
    # Recover recipients through the linked application where possible; do not invent recipients.
    op.execute(sa.text("""
        UPDATE notification_deliveries AS delivery
        SET recipient = candidate.email
        FROM assessment_invitations AS invitation
        JOIN applications AS application ON application.id = invitation.application_id
        JOIN candidates AS candidate ON candidate.id = application.candidate_id
        WHERE delivery.invitation_id = invitation.id
          AND delivery.recipient IS NULL
    """))
    _set_not_null_if_safe("notification_deliveries", "recipient")

    # Required ORM lookup indexes and uniqueness constraints, only when absent.
    _ensure_index("assessment_blueprints", "ix_assessment_blueprints_job_id", ["job_id"])
    _ensure_index("assessment_blueprints", "ix_assessment_blueprints_job_status", ["job_id", "status"])
    _ensure_index("assessment_blueprints", "ix_assessment_blueprints_status", ["status"])
    _ensure_index("assessment_sections", "ix_assessment_sections_blueprint_id", ["blueprint_id"])
    _ensure_index("assessment_questions", "ix_assessment_questions_section_id", ["section_id"])
    _ensure_index("assessment_question_versions", "ix_assessment_question_versions_question_id", ["question_id"])
    _ensure_index("assessment_invitations", "ix_assessment_invitations_application_id", ["application_id"])
    _ensure_index("assessment_invitations", "ix_assessment_invitations_blueprint_id", ["blueprint_id"])
    _ensure_index("assessment_invitations", "ix_assessment_invitations_token_hash", ["token_hash"])
    _ensure_index("assessment_invitations", "ix_assessment_invitations_status", ["status"])
    _ensure_index("assessment_invitations", "ix_assessment_invitations_status_expiry", ["status", "expires_at"])
    _ensure_index("assessment_attempts", "ix_assessment_attempts_invitation_id", ["invitation_id"])
    _ensure_index("assessment_attempts", "ix_assessment_attempts_status", ["status"])
    _ensure_index("assessment_answers", "ix_assessment_answers_attempt_id", ["attempt_id"])
    _ensure_index("assessment_answers", "ix_assessment_answers_question_id", ["question_id"])
    _ensure_index("assessment_results", "ix_assessment_results_attempt_id", ["attempt_id"])
    _ensure_index("notification_deliveries", "ix_notification_deliveries_invitation_id", ["invitation_id"])
    _ensure_index("notification_deliveries", "ix_notification_deliveries_status", ["status"])
    _ensure_index("notification_deliveries", "ix_notification_deliveries_invitation_status", ["invitation_id", "status"])

    _ensure_unique("assessment_blueprints", "uq_assessment_blueprint_job_title_version", ["job_id", "title", "version"])
    _ensure_unique("assessment_sections", "uq_assessment_section_position", ["blueprint_id", "position"])
    _ensure_unique("assessment_question_versions", "uq_assessment_question_version", ["question_id", "version_number"])
    _ensure_unique("assessment_invitations", "uq_assessment_invitation_application_blueprint", ["application_id", "blueprint_id"])
    _ensure_unique("assessment_answers", "uq_assessment_answer_attempt_question", ["attempt_id", "question_id"])
    _ensure_unique("notification_deliveries", "uq_notification_delivery_idempotency", ["idempotency_key"])


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("applications"):
        raise RuntimeError("Cannot install assessment workflow: applications table is missing.")

    application_columns = {item["name"] for item in inspector.get_columns("applications")}
    if "receipt_token_hash" not in application_columns:
        op.add_column("applications", sa.Column("receipt_token_hash", sa.String(length=64), nullable=True))
    existing_indexes = {item["name"] for item in sa.inspect(bind).get_indexes("applications")}
    if "ix_applications_receipt_token_hash" not in existing_indexes:
        op.create_index("ix_applications_receipt_token_hash", "applications", ["receipt_token_hash"], unique=True)

    present = {table for table in ASSESSMENT_TABLES if _has_table(table)}
    if present:
        if present != set(ASSESSMENT_TABLES):
            missing = sorted(set(ASSESSMENT_TABLES) - present)
            raise RuntimeError(
                "Partial legacy assessment schema detected; refusing to create or drop tables. "
                f"Missing tables: {missing}"
            )
        _reconcile_existing_assessment_schema()
        return

    # Fresh database: create the current canonical schema.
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
    raise RuntimeError(
        "Assessment workflow migration is forward-only. Use a verified database restore instead of dropping assessment tables."
    )
