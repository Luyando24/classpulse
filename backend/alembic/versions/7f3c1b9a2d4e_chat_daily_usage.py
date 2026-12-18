"""chat daily usage

Revision ID: 7f3c1b9a2d4e
Revises: efd457857442
Create Date: 2026-12-18 16:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '7f3c1b9a2d4e'
down_revision: Union[str, None] = 'efd457857442'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'chat_daily_usage',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('student_id', sa.Integer(), nullable=False),
        sa.Column('day', sa.Date(), nullable=False),
        sa.Column('count', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['student_id'], ['students.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('student_id', 'day', name='uq_chat_daily_usage_student_day'),
    )
    with op.batch_alter_table('chat_daily_usage', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_chat_daily_usage_day'), ['day'], unique=False)
        batch_op.create_index(batch_op.f('ix_chat_daily_usage_student_id'), ['student_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('chat_daily_usage', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_chat_daily_usage_student_id'))
        batch_op.drop_index(batch_op.f('ix_chat_daily_usage_day'))

    op.drop_table('chat_daily_usage')
