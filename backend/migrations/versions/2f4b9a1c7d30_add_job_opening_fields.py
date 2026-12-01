"""Persist the full job-opening form fields.

Revision ID: 2f4b9a1c7d30
Revises: fc7852dae5f2
Create Date: 2026-12-01
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "2f4b9a1c7d30"
down_revision: Union[str, Sequence[str], None] = "fc7852dae5f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("location", sa.String(length=255), nullable=True))
    op.add_column("jobs", sa.Column("employment_type", sa.String(length=50), nullable=True))
    op.add_column("jobs", sa.Column("experience_min", sa.Integer(), nullable=True))
    op.add_column("jobs", sa.Column("experience_max", sa.Integer(), nullable=True))
    op.add_column("jobs", sa.Column("salary_min", sa.BigInteger(), nullable=True))
    op.add_column("jobs", sa.Column("salary_max", sa.BigInteger(), nullable=True))
    op.add_column("jobs", sa.Column("description", sa.Text(), nullable=True))
    op.add_column("jobs", sa.Column("education", sa.Text(), nullable=True))
    op.add_column("jobs", sa.Column("skills", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("jobs", "skills")
    op.drop_column("jobs", "education")
    op.drop_column("jobs", "description")
    op.drop_column("jobs", "salary_max")
    op.drop_column("jobs", "salary_min")
    op.drop_column("jobs", "experience_max")
    op.drop_column("jobs", "experience_min")
    op.drop_column("jobs", "employment_type")
    op.drop_column("jobs", "location")
