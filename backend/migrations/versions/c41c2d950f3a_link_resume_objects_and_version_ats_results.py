"""Link application uploads and ATS evaluations to immutable processing inputs.

Revision ID: c41c2d950f3a
Revises: a91c4e7d2b60
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c41c2d950f3a"
down_revision: Union[str, Sequence[str], None] = "a91c4e7d2b60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # The candidate email unique constraint already creates an index for lookup.
    # Remove the redundant legacy non-unique index without changing candidate data.
    op.drop_index("ix_candidates_email", table_name="candidates")
    op.add_column("applications", sa.Column("resume_s3_key", sa.String(length=1024), nullable=True))
    op.add_column("applications", sa.Column("resume_sha256", sa.String(length=64), nullable=True))
    op.add_column("applications", sa.Column("identity_photo_s3_key", sa.String(length=1024), nullable=True))
    op.add_column("applications", sa.Column("candidate_reported_experience", sa.String(length=120), nullable=True))
    op.add_column(
        "applications",
        sa.Column("identity_verification_consented", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column("applications", sa.Column("identity_verification_consent_at", sa.DateTime(), nullable=True))

    op.add_column("ats_results", sa.Column("result_identity", sa.String(length=64), nullable=True))
    op.add_column("ats_results", sa.Column("resume_fingerprint", sa.String(length=64), nullable=True))
    op.add_column("ats_results", sa.Column("config_fingerprint", sa.String(length=64), nullable=True))
    op.add_column("ats_results", sa.Column("jd_role", sa.String(length=80), nullable=True))
    op.add_column("ats_results", sa.Column("jd_version_number", sa.Integer(), nullable=True))
    op.add_column("ats_results", sa.Column("jd_content_sha256", sa.String(length=64), nullable=True))
    op.add_column("ats_results", sa.Column("applicable_weight_pct", sa.Float(), nullable=True))
    op.add_column(
        "ats_results",
        sa.Column("human_review_required", sa.Boolean(), server_default=sa.true(), nullable=False),
    )
    op.add_column("ats_results", sa.Column("recommendation", sa.String(length=160), nullable=True))
    op.add_column("ats_results", sa.Column("result_s3_key", sa.String(length=1024), nullable=True))
    op.create_index("uq_ats_results_result_identity", "ats_results", ["result_identity"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_ats_results_result_identity", table_name="ats_results")
    op.drop_column("ats_results", "result_s3_key")
    op.drop_column("ats_results", "recommendation")
    op.drop_column("ats_results", "human_review_required")
    op.drop_column("ats_results", "applicable_weight_pct")
    op.drop_column("ats_results", "jd_content_sha256")
    op.drop_column("ats_results", "jd_version_number")
    op.drop_column("ats_results", "jd_role")
    op.drop_column("ats_results", "config_fingerprint")
    op.drop_column("ats_results", "resume_fingerprint")
    op.drop_column("ats_results", "result_identity")
    op.drop_column("applications", "identity_verification_consent_at")
    op.drop_column("applications", "identity_verification_consented")
    op.drop_column("applications", "identity_photo_s3_key")
    op.drop_column("applications", "candidate_reported_experience")
    op.drop_column("applications", "resume_sha256")
    op.drop_column("applications", "resume_s3_key")
    op.create_index("ix_candidates_email", "candidates", ["email"], unique=False)
