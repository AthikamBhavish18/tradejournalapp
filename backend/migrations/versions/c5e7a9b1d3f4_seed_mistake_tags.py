"""seed mistake-kind tags (PRD §5.2 mistake costing examples)

Revision ID: c5e7a9b1d3f4
Revises: b3d5f7a9c1e2
Create Date: 2026-07-24

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.models.base import DEFAULT_USER_ID

revision: str = "c5e7a9b1d3f4"
down_revision: Union[str, None] = "b3d5f7a9c1e2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

tag_table = sa.table(
    "tag",
    sa.column("user_id", sa.String),
    sa.column("name", sa.String),
    sa.column("kind", sa.String),
    sa.column("color", sa.String),
)

SEED_NAMES = ["moved stop", "oversized", "no setup", "chased", "revenge"]

SEED_ROWS = [dict(user_id=DEFAULT_USER_ID, name=name, kind="mistake", color="#dc2626") for name in SEED_NAMES]


def upgrade() -> None:
    op.bulk_insert(tag_table, SEED_ROWS)


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(tag_table.delete().where(tag_table.c.name.in_(SEED_NAMES), tag_table.c.kind == "mistake"))
