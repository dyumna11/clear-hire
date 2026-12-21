"""add_interview_type_and_date

Revision ID: d1e2f3a4b5c6
Revises: 9c4f2a1d8e7b
Create Date: 2026-12-21 20:25:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd1e2f3a4b5c6'
down_revision: Union[str, Sequence[str], None] = '9c4f2a1d8e7b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'interviews',
        sa.Column(
            'interview_type',
            sa.String(length=80),
            server_default='Other',
            nullable=False,
        ),
    )
    op.add_column(
        'interviews',
        sa.Column(
            'interview_date',
            sa.Date(),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column('interviews', 'interview_date')
    op.drop_column('interviews', 'interview_type')
