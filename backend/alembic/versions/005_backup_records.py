"""Add backup_records table for database backups and recovery verification

Revision ID: 005_backup_records
Revises: 004_job_runs
Create Date: 2026-11-28 22:05:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '005_backup_records'
down_revision: Union[str, None] = '004_job_runs'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'backup_records',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('instance_id', sa.Integer(), nullable=False),
        sa.Column('backup_name', sa.String(length=255), nullable=False),
        sa.Column('file_path', sa.String(length=512), nullable=False),
        sa.Column('file_size_bytes', sa.BigInteger(), nullable=True),
        sa.Column('status', sa.String(length=32), nullable=False),
        sa.Column('verification_status', sa.String(length=32), nullable=False, server_default='unverified'),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('verification_details', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['instance_id'], ['database_instances.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_backup_records_id'), 'backup_records', ['id'], unique=False)
    op.create_index(op.f('ix_backup_records_instance_id'), 'backup_records', ['instance_id'], unique=False)
    op.create_index(op.f('ix_backup_records_status'), 'backup_records', ['status'], unique=False)
    op.create_index(op.f('ix_backup_records_started_at'), 'backup_records', ['started_at'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_backup_records_started_at'), table_name='backup_records')
    op.drop_index(op.f('ix_backup_records_status'), table_name='backup_records')
    op.drop_index(op.f('ix_backup_records_instance_id'), table_name='backup_records')
    op.drop_index(op.f('ix_backup_records_id'), table_name='backup_records')
    op.drop_table('backup_records')
