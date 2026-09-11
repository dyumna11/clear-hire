"""add_interview_and_evaluation_sources

Revision ID: 7a8e1b2c3d4e
Revises: 5d7558038769
Create Date: 2026-09-12 01:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7a8e1b2c3d4e'
down_revision: Union[str, Sequence[str], None] = '5d7558038769'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create interviews table
    op.create_table(
        'interviews',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('candidate_id', sa.Integer(), nullable=False),
        sa.Column('campaign_id', sa.Integer(), nullable=False),
        sa.Column('transcript', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=50), server_default='draft', nullable=False),
        sa.Column('interview_analysis', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['candidate_id'], ['candidates.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['campaign_id'], ['campaigns.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_interviews_id'), 'interviews', ['id'], unique=False)
    op.create_index(op.f('ix_interviews_candidate_id'), 'interviews', ['candidate_id'], unique=False)
    op.create_index(op.f('ix_interviews_campaign_id'), 'interviews', ['campaign_id'], unique=False)

    # 2. Update evaluations table to support multi-source evaluations
    op.alter_column('evaluations', 'assessment_id', existing_type=sa.Integer(), nullable=True)
    op.add_column('evaluations', sa.Column('candidate_id', sa.Integer(), nullable=True))
    op.add_column('evaluations', sa.Column('interview_id', sa.Integer(), nullable=True))
    op.add_column('evaluations', sa.Column('sources_used', sa.JSON(), nullable=True))
    op.add_column('evaluations', sa.Column('evidence_summary', sa.JSON(), nullable=True))
    op.create_foreign_key('fk_evaluations_candidate_id', 'evaluations', 'candidates', ['candidate_id'], ['id'], ondelete='CASCADE')
    op.create_foreign_key('fk_evaluations_interview_id', 'evaluations', 'interviews', ['interview_id'], ['id'], ondelete='SET NULL')
    op.create_index(op.f('ix_evaluations_candidate_id'), 'evaluations', ['candidate_id'], unique=False)
    op.create_index(op.f('ix_evaluations_interview_id'), 'evaluations', ['interview_id'], unique=False)

    # Backfill candidate_id on evaluations from assessments
    op.execute(
        "UPDATE evaluations SET candidate_id = assessments.candidate_id FROM assessments WHERE evaluations.assessment_id = assessments.id"
    )

    # 3. Update candidate_access_tokens to support interview feedback
    op.alter_column('candidate_access_tokens', 'assessment_id', existing_type=sa.Integer(), nullable=True)
    op.add_column('candidate_access_tokens', sa.Column('interview_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_candidate_access_tokens_interview_id', 'candidate_access_tokens', 'interviews', ['interview_id'], ['id'], ondelete='CASCADE')


def downgrade() -> None:
    # 3. Revert candidate_access_tokens
    op.drop_constraint('fk_candidate_access_tokens_interview_id', 'candidate_access_tokens', type_='foreignkey')
    op.drop_column('candidate_access_tokens', 'interview_id')
    op.alter_column('candidate_access_tokens', 'assessment_id', existing_type=sa.Integer(), nullable=False)

    # 2. Revert evaluations
    op.drop_index(op.f('ix_evaluations_interview_id'), table_name='evaluations')
    op.drop_index(op.f('ix_evaluations_candidate_id'), table_name='evaluations')
    op.drop_constraint('fk_evaluations_interview_id', 'evaluations', type_='foreignkey')
    op.drop_constraint('fk_evaluations_candidate_id', 'evaluations', type_='foreignkey')
    op.drop_column('evaluations', 'evidence_summary')
    op.drop_column('evaluations', 'sources_used')
    op.drop_column('evaluations', 'interview_id')
    op.drop_column('evaluations', 'candidate_id')
    op.alter_column('evaluations', 'assessment_id', existing_type=sa.Integer(), nullable=False)

    # 1. Drop interviews table
    op.drop_index(op.f('ix_interviews_campaign_id'), table_name='interviews')
    op.drop_index(op.f('ix_interviews_candidate_id'), table_name='interviews')
    op.drop_index(op.f('ix_interviews_id'), table_name='interviews')
    op.drop_table('interviews')
