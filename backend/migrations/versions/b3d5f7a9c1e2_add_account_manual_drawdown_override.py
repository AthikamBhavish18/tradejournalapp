"""add account manual drawdown override fields (PRD §3 known limitation)

Revision ID: b3d5f7a9c1e2
Revises: a1c2e4f6b8d0
Create Date: 2026-07-24
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b3d5f7a9c1e2"
down_revision: Union[str, None] = "a1c2e4f6b8d0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("account", sa.Column("manual_drawdown_remaining", sa.Numeric(20, 8), nullable=True))
    op.add_column("account", sa.Column("manual_drawdown_updated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("account", "manual_drawdown_updated_at")
    op.drop_column("account", "manual_drawdown_remaining")
