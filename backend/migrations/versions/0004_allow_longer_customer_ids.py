"""allow longer customer IDs, because imported ones come from other systems

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-23 02:20:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '0004'
down_revision: Union[str, None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column('customers', 'code', existing_type=sa.String(length=20), type_=sa.String(length=64), existing_nullable=False)


def downgrade() -> None:
    op.alter_column('customers', 'code', existing_type=sa.String(length=64), type_=sa.String(length=20), existing_nullable=False)
