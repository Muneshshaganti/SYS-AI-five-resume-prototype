"""Persist consent-based proctor events, delivery callbacks and approved final scores.

Revision ID: c7d4e8f1a290
Revises: f4a6c9d21b70
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c7d4e8f1a290"
down_revision: Union[str, Sequence[str], None] = "f4a6c9d21b70"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("assessment_invitations", sa.Column("proctoring_consented_at", sa.DateTime(), nullable=True))
    op.add_column("assessment_invitations", sa.Column("proctoring_consent_version", sa.String(length=40), nullable=True))

    op.create_table(
        "proctoring_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("attempt_id", sa.Integer(), sa.ForeignKey("assessment_attempts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("invitation_id", sa.Integer(), sa.ForeignKey("assessment_invitations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("client_event_id", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("received_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("event_data", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.UniqueConstraint("attempt_id", "client_event_id", name="uq_proctoring_event_attempt_client_id"),
    )
    op.create_index("ix_proctoring_events_attempt_id", "proctoring_events", ["attempt_id"])
    op.create_index("ix_proctoring_events_invitation_id", "proctoring_events", ["invitation_id"])
    op.create_index("ix_proctoring_events_event_type", "proctoring_events", ["event_type"])
    op.create_index("ix_proctoring_events_occurred_at", "proctoring_events", ["occurred_at"])

    op.create_table(
        "proctoring_review_actions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("event_id", sa.Integer(), sa.ForeignKey("proctoring_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reviewer_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(length=24), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_proctoring_review_actions_event_id", "proctoring_review_actions", ["event_id"])

    op.add_column("notification_deliveries", sa.Column("delivery_reference", sa.String(length=64), nullable=True))
    op.add_column("notification_deliveries", sa.Column("last_provider_status_at", sa.DateTime(), nullable=True))
    op.create_index("uq_notification_delivery_reference", "notification_deliveries", ["delivery_reference"], unique=True)

    op.create_table(
        "notification_delivery_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("delivery_id", sa.Integer(), sa.ForeignKey("notification_deliveries.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", sa.String(length=40), nullable=False),
        sa.Column("provider_event_id", sa.String(length=160), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("summary", sa.String(length=500), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("provider", "provider_event_id", name="uq_notification_delivery_event_provider_id"),
    )
    op.create_index("ix_notification_delivery_events_delivery_id", "notification_delivery_events", ["delivery_id"])

    op.add_column("interviews", sa.Column("calendar_provider", sa.String(length=40), nullable=True))
    op.add_column("interviews", sa.Column("calendar_event_id", sa.String(length=255), nullable=True))
    op.add_column("interviews", sa.Column("calendar_status", sa.String(length=30), nullable=True))
    op.add_column("interviews", sa.Column("calendar_last_error", sa.String(length=500), nullable=True))

    op.create_table(
        "final_scoring_policies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("weights", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="DRAFT"),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("approved_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("version", name="uq_final_scoring_policy_version"),
    )
    op.create_index("ix_final_scoring_policies_status", "final_scoring_policies", ["status"])

    op.create_table(
        "final_scoring_policy_audit",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("policy_id", sa.Integer(), sa.ForeignKey("final_scoring_policies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(length=30), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_final_scoring_policy_audit_policy_id", "final_scoring_policy_audit", ["policy_id"])


def downgrade() -> None:
    op.drop_table("final_scoring_policy_audit")
    op.drop_index("ix_final_scoring_policies_status", table_name="final_scoring_policies")
    op.drop_table("final_scoring_policies")
    op.drop_column("interviews", "calendar_last_error")
    op.drop_column("interviews", "calendar_status")
    op.drop_column("interviews", "calendar_event_id")
    op.drop_column("interviews", "calendar_provider")
    op.drop_index("ix_notification_delivery_events_delivery_id", table_name="notification_delivery_events")
    op.drop_table("notification_delivery_events")
    op.drop_index("uq_notification_delivery_reference", table_name="notification_deliveries")
    op.drop_column("notification_deliveries", "last_provider_status_at")
    op.drop_column("notification_deliveries", "delivery_reference")
    op.drop_index("ix_proctoring_review_actions_event_id", table_name="proctoring_review_actions")
    op.drop_table("proctoring_review_actions")
    op.drop_index("ix_proctoring_events_occurred_at", table_name="proctoring_events")
    op.drop_index("ix_proctoring_events_event_type", table_name="proctoring_events")
    op.drop_index("ix_proctoring_events_invitation_id", table_name="proctoring_events")
    op.drop_index("ix_proctoring_events_attempt_id", table_name="proctoring_events")
    op.drop_table("proctoring_events")
    op.drop_column("assessment_invitations", "proctoring_consent_version")
    op.drop_column("assessment_invitations", "proctoring_consented_at")
