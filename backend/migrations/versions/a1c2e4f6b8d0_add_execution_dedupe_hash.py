"""add execution.dedupe_hash for import dedup fallback (PRD §4)

Revision ID: a1c2e4f6b8d0
Revises: df8b520ef5d7
Create Date: 2026-07-24
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a1c2e4f6b8d0"
down_revision: Union[str, None] = "df8b520ef5d7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("execution", sa.Column("dedupe_hash", sa.String(64), nullable=True))
    op.create_index(
        "uq_execution_account_dedupe_hash",
        "execution",
        ["account_id", "dedupe_hash"],
        unique=True,
        postgresql_where=sa.text("dedupe_hash IS NOT NULL"),
        sqlite_where=sa.text("dedupe_hash IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_execution_account_dedupe_hash", table_name="execution")
    op.drop_column("execution", "dedupe_hash")
