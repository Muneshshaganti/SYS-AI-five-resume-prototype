
"""replace job id with role in ats configurations

Revision ID: f033cdadfc4b
Revises: d1d501cd240a
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f033cdadfc4b'
down_revision: Union[str, Sequence[str], None] = 'd1d501cd240a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add role column (table is currently empty)
    op.add_column(
        'ats_configurations',
        sa.Column('role', sa.String(length=100), nullable=False)
    )

    # Remove old job-based index and unique constraint
    op.drop_index(
        op.f('ix_ats_configurations_job_id'),
        table_name='ats_configurations'
    )

    op.drop_constraint(
        op.f('uq_ats_job_version'),
        'ats_configurations',
        type_='unique'
    )

    # Create role-based index and unique constraint
    op.create_index(
        op.f('ix_ats_configurations_role'),
        'ats_configurations',
        ['role'],
        unique=False
    )

    op.create_unique_constraint(
        'uq_ats_role_version',
        'ats_configurations',
        ['role', 'version_number']
    )

    # Remove only the old job_id foreign key and column
    op.drop_constraint(
        op.f('ats_configurations_job_id_fkey'),
        'ats_configurations',
        type_='foreignkey'
    )

    op.drop_column('ats_configurations', 'job_id')


def downgrade() -> None:
    # Restore job_id column
    op.add_column(
        'ats_configurations',
        sa.Column(
            'job_id',
            sa.INTEGER(),
            autoincrement=False,
            nullable=False
        )
    )

    # Restore job_id foreign key
    op.create_foreign_key(
        op.f('ats_configurations_job_id_fkey'),
        'ats_configurations',
        'jobs',
        ['job_id'],
        ['id']
    )

    # Restore old unique constraint and index
    op.drop_constraint(
        'uq_ats_role_version',
        'ats_configurations',
        type_='unique'
    )

    op.drop_index(
        op.f('ix_ats_configurations_role'),
        table_name='ats_configurations'
    )

    op.create_unique_constraint(
        op.f('uq_ats_job_version'),
        'ats_configurations',
        ['job_id', 'version_number']
    )

    op.create_index(
        op.f('ix_ats_configurations_job_id'),
        'ats_configurations',
        ['job_id'],
        unique=False
    )

    op.drop_column('ats_configurations', 'role')
