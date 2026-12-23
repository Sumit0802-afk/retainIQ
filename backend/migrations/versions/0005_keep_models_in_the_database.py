"""keep trained models in the database, because hosting services erase files on every restart

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-23 02:45:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '0005'
down_revision: Union[str, None] = '0004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('model_runs', sa.Column('artifact', sa.LargeBinary(), nullable=True))


def downgrade() -> None:
    op.drop_column('model_runs', 'artifact')
