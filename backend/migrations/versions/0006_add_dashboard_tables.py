"""add the customer's industry, saved dashboard layouts and insights

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-23 04:10:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '0006'
down_revision: Union[str, None] = '0005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('customers', sa.Column('industry', sa.String(length=80), nullable=True))
    # The demo workspace's invented companies carry their line of business in their name, such as "Kesar Retail".
    # Real customers are never guessed at.
    op.execute("""
        UPDATE customers c SET industry = split_part(c.company, ' ', 2)
        FROM organizations o
        WHERE o.id = c.organization_id AND o.slug = 'demo-workspace' AND c.is_synthetic AND split_part(c.company, ' ', 2) <> ''
    """)
    op.create_table('dashboard_layouts',
    sa.Column('organization_id', sa.BigInteger(), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('active_view', sa.String(length=20), nullable=False),
    sa.Column('layouts', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], name=op.f('fk_dashboard_layouts_organization_id_organizations'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_dashboard_layouts_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_dashboard_layouts')),
    sa.UniqueConstraint('user_id', 'organization_id', name=op.f('uq_dashboard_layouts_user_id_organization_id'))
    )
    op.create_index(op.f('ix_dashboard_layouts_organization_id'), 'dashboard_layouts', ['organization_id'], unique=False)
    op.create_table('dashboard_insights',
    sa.Column('organization_id', sa.BigInteger(), nullable=False),
    sa.Column('created_by_id', sa.BigInteger(), nullable=True),
    sa.Column('scope', sa.String(length=400), nullable=False),
    sa.Column('as_of', sa.Date(), nullable=False),
    sa.Column('content', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], name=op.f('fk_dashboard_insights_created_by_id_users'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], name=op.f('fk_dashboard_insights_organization_id_organizations'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_dashboard_insights')),
    sa.UniqueConstraint('organization_id', 'scope', name=op.f('uq_dashboard_insights_organization_id_scope'))
    )
    op.create_index(op.f('ix_dashboard_insights_created_by_id'), 'dashboard_insights', ['created_by_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_dashboard_insights_created_by_id'), table_name='dashboard_insights')
    op.drop_table('dashboard_insights')
    op.drop_index(op.f('ix_dashboard_layouts_organization_id'), table_name='dashboard_layouts')
    op.drop_table('dashboard_layouts')
    op.drop_column('customers', 'industry')
