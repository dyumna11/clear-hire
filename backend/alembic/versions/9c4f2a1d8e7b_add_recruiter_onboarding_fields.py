"""add_recruiter_onboarding_fields

Revision ID: 9c4f2a1d8e7b
Revises: 7a8e1b2c3d4e
Create Date: 2026-12-21 02:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9c4f2a1d8e7b'
down_revision: Union[str, Sequence[str], None] = '7a8e1b2c3d4e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'recruiters',
        sa.Column(
            'onboarding_status',
            sa.String(length=32),
            server_default='not_started',
            nullable=False,
        ),
    )
    op.add_column(
        'recruiters',
        sa.Column(
            'onboarding_step',
            sa.Integer(),
            server_default='0',
            nullable=False,
        ),
    )
    op.add_column(
        'recruiters',
        sa.Column(
            'onboarding_updated_at',
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column('recruiters', 'onboarding_updated_at')
    op.drop_column('recruiters', 'onboarding_step')
    op.drop_column('recruiters', 'onboarding_status')
