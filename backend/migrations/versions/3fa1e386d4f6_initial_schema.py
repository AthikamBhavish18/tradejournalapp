"""initial schema

Revision ID: 3fa1e386d4f6
Revises:
Create Date: 2026-07-23

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.models.base import DEFAULT_USER_ID
from app.models.enums import (
    AccountKind,
    AttachmentKind,
    EventImpact,
    ImportStatus,
    InstrumentKind,
    JournalKind,
    Session,
    Side,
    TagKind,
    TradeStatus,
    TrailingDdBasis,
)

revision: str = "3fa1e386d4f6"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NUMERIC = sa.Numeric(20, 8)


def _enum(py_enum, name: str) -> sa.Enum:
    # values_callable: without it, sa.Enum's CHECK constraint lists member
    # .name (e.g. 'FUTURES') while every INSERT in this file — and the app's
    # own model layer, see app/models/base.py:sa_enum — uses member .value
    # ('futures'). SQLite doesn't enforce CHECK constraints so this gap is
    # invisible locally; Postgres does, and would reject the seed insert.
    return sa.Enum(
        py_enum, name=name, native_enum=False, validate_strings=True, values_callable=lambda x: [e.value for e in x]
    )


def _user_scoped_columns() -> list[sa.Column]:
    return [sa.Column("user_id", sa.String(36), nullable=False, server_default=DEFAULT_USER_ID)]


def _timestamp_columns() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "prop_ruleset",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("firm", sa.String(120), nullable=False),
        sa.Column("trailing_dd_amount", NUMERIC),
        sa.Column("trailing_dd_basis", _enum(TrailingDdBasis, "trailing_dd_basis")),
        sa.Column("trailing_locks_at_breakeven", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("daily_loss_limit", NUMERIC),
        sa.Column("profit_target", NUMERIC),
        sa.Column("consistency_pct", sa.Numeric(5, 2)),
        sa.Column("max_contracts", sa.Integer()),
        sa.Column("notes", sa.Text()),
        *_user_scoped_columns(),
        *_timestamp_columns(),
    )
    op.create_index("ix_prop_ruleset_user_id", "prop_ruleset", ["user_id"])

    op.create_table(
        "instrument",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("root_symbol", sa.String(20), nullable=False, unique=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("kind", _enum(InstrumentKind, "instrument_kind"), nullable=False),
        sa.Column("exchange", sa.String(40), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("point_value", NUMERIC, nullable=False),
        sa.Column("tick_size", NUMERIC, nullable=False),
        sa.Column("qty_unit", sa.String(20), nullable=False),
        sa.Column("session_tz", sa.String(60), nullable=False, server_default="America/New_York"),
        sa.Column("day_roll_time", sa.Time(), nullable=False),
        sa.Column("correlation_group", sa.String(40)),
        *_user_scoped_columns(),
        *_timestamp_columns(),
    )
    op.create_index("ix_instrument_root_symbol", "instrument", ["root_symbol"])
    op.create_index("ix_instrument_correlation_group", "instrument", ["correlation_group"])
    op.create_index("ix_instrument_user_id", "instrument", ["user_id"])

    op.create_table(
        "account",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("broker", sa.String(120), nullable=False),
        sa.Column("kind", _enum(AccountKind, "account_kind"), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("starting_balance", NUMERIC, nullable=False),
        sa.Column("prop_ruleset_id", sa.Integer(), sa.ForeignKey("prop_ruleset.id")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        *_user_scoped_columns(),
        *_timestamp_columns(),
    )
    op.create_index("ix_account_user_id", "account", ["user_id"])

    op.create_table(
        "playbook",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("market", sa.String(40)),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        *_user_scoped_columns(),
        *_timestamp_columns(),
    )
    op.create_index("ix_playbook_user_id", "playbook", ["user_id"])

    op.create_table(
        "playbook_rule",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("playbook_id", sa.Integer(), sa.ForeignKey("playbook.id", ondelete="CASCADE"), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        *_user_scoped_columns(),
        *_timestamp_columns(),
    )
    op.create_index("ix_playbook_rule_playbook_id", "playbook_rule", ["playbook_id"])
    op.create_index("ix_playbook_rule_user_id", "playbook_rule", ["user_id"])

    op.create_table(
        "econ_event",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("impact", _enum(EventImpact, "event_impact"), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        *_timestamp_columns(),
    )
    op.create_index("ix_econ_event_scheduled_at", "econ_event", ["scheduled_at"])

    op.create_table(
        "import_batch",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source", sa.String(40), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("imported_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "status",
            _enum(ImportStatus, "import_status"),
            nullable=False,
            server_default=ImportStatus.PENDING_REVIEW.value,
        ),
        sa.Column("error_log", sa.Text()),
        *_user_scoped_columns(),
        *_timestamp_columns(),
    )
    op.create_index("ix_import_batch_user_id", "import_batch", ["user_id"])

    op.create_table(
        "trade",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("account.id"), nullable=False),
        sa.Column("instrument_id", sa.Integer(), sa.ForeignKey("instrument.id"), nullable=False),
        sa.Column("root_symbol", sa.String(20), nullable=False),
        sa.Column("contract_symbol", sa.String(20), nullable=False),
        sa.Column("direction", sa.Integer(), nullable=False),
        sa.Column(
            "status", _enum(TradeStatus, "trade_status"), nullable=False, server_default=TradeStatus.OPEN.value
        ),
        sa.Column("void_reason", sa.Text()),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
        sa.Column("session_date", sa.Date()),
        sa.Column("session", _enum(Session, "session_tag")),
        sa.Column("max_quantity", NUMERIC, nullable=False),
        sa.Column("avg_entry", NUMERIC, nullable=False),
        sa.Column("avg_exit", NUMERIC),
        sa.Column("planned_entry", NUMERIC),
        sa.Column("initial_stop", NUMERIC),
        sa.Column("planned_target", NUMERIC),
        sa.Column("entry_slippage_ticks", NUMERIC),
        sa.Column("entry_slippage_r", NUMERIC),
        sa.Column("gross_pnl", NUMERIC),
        sa.Column("fees", NUMERIC),
        sa.Column("pnl_native", NUMERIC),
        sa.Column("fx_rate_used", NUMERIC, nullable=False, server_default="1"),
        sa.Column("pnl_account", NUMERIC),
        sa.Column("r_multiple", NUMERIC),
        sa.Column("mfe_price", NUMERIC),
        sa.Column("mae_price", NUMERIC),
        sa.Column("hold_seconds", sa.Integer()),
        sa.Column("playbook_id", sa.Integer(), sa.ForeignKey("playbook.id")),
        sa.Column("confidence", sa.Integer()),
        sa.Column("near_econ_event_id", sa.Integer(), sa.ForeignKey("econ_event.id")),
        sa.Column("notes", sa.Text()),
        sa.CheckConstraint("direction IN (1, -1)", name="ck_trade_direction"),
        *_user_scoped_columns(),
        *_timestamp_columns(),
    )
    op.create_index("ix_trade_account_id", "trade", ["account_id"])
    op.create_index("ix_trade_instrument_id", "trade", ["instrument_id"])
    op.create_index("ix_trade_account_session_date", "trade", ["account_id", "session_date"])
    op.create_index("ix_trade_root_symbol", "trade", ["root_symbol"])
    op.create_index("ix_trade_session", "trade", ["session"])
    op.create_index("ix_trade_user_id", "trade", ["user_id"])

    op.create_table(
        "execution",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("account.id"), nullable=False),
        sa.Column("instrument_id", sa.Integer(), sa.ForeignKey("instrument.id"), nullable=False),
        sa.Column("contract_symbol", sa.String(20), nullable=False),
        sa.Column("side", _enum(Side, "execution_side"), nullable=False),
        sa.Column("quantity", NUMERIC, nullable=False),
        sa.Column("price", NUMERIC, nullable=False),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fee", NUMERIC, nullable=False, server_default="0"),
        sa.Column("commission", NUMERIC, nullable=False, server_default="0"),
        sa.Column("external_id", sa.String(120)),
        sa.Column("import_batch_id", sa.Integer(), sa.ForeignKey("import_batch.id")),
        sa.Column("trade_id", sa.Integer(), sa.ForeignKey("trade.id", ondelete="SET NULL")),
        sa.UniqueConstraint("account_id", "external_id", name="uq_execution_account_external_id"),
        *_user_scoped_columns(),
        *_timestamp_columns(),
    )
    op.create_index("ix_execution_account_id", "execution", ["account_id"])
    op.create_index("ix_execution_instrument_id", "execution", ["instrument_id"])
    op.create_index("ix_execution_trade_id", "execution", ["trade_id"])
    op.create_index("ix_execution_account_symbol_time", "execution", ["account_id", "contract_symbol", "executed_at"])
    op.create_index("ix_execution_user_id", "execution", ["user_id"])

    op.create_table(
        "trade_rule_check",
        sa.Column("trade_id", sa.Integer(), sa.ForeignKey("trade.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("rule_id", sa.Integer(), sa.ForeignKey("playbook_rule.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("followed", sa.Boolean(), nullable=False),
    )

    op.create_table(
        "tag",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("kind", _enum(TagKind, "tag_kind"), nullable=False),
        sa.Column("color", sa.String(20), nullable=False),
        *_user_scoped_columns(),
        *_timestamp_columns(),
    )
    op.create_index("ix_tag_user_id", "tag", ["user_id"])

    op.create_table(
        "trade_tag",
        sa.Column("trade_id", sa.Integer(), sa.ForeignKey("trade.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("tag_id", sa.Integer(), sa.ForeignKey("tag.id", ondelete="CASCADE"), primary_key=True),
    )

    op.create_table(
        "attachment",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("trade_id", sa.Integer(), sa.ForeignKey("trade.id", ondelete="CASCADE"), nullable=False),
        sa.Column("s3_key", sa.String(500), nullable=False),
        sa.Column("kind", _enum(AttachmentKind, "attachment_kind"), nullable=False),
        sa.Column("caption", sa.String(500)),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        *_user_scoped_columns(),
        *_timestamp_columns(),
    )
    op.create_index("ix_attachment_trade_id", "attachment", ["trade_id"])
    op.create_index("ix_attachment_user_id", "attachment", ["user_id"])

    op.create_table(
        "journal_entry",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("account.id"), nullable=False),
        sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("kind", _enum(JournalKind, "journal_kind"), nullable=False),
        sa.Column("content", sa.Text()),
        sa.Column("mood", sa.String(40)),
        sa.Column("market_conditions", sa.Text()),
        sa.UniqueConstraint("account_id", "entry_date", "kind", name="uq_journal_entry_account_date_kind"),
        *_user_scoped_columns(),
        *_timestamp_columns(),
    )
    op.create_index("ix_journal_entry_account_id", "journal_entry", ["account_id"])
    op.create_index("ix_journal_entry_user_id", "journal_entry", ["user_id"])

    op.create_table(
        "daily_stat",
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("account.id"), primary_key=True),
        sa.Column("session_date", sa.Date(), primary_key=True),
        sa.Column("net_pnl", NUMERIC, nullable=False, server_default="0"),
        sa.Column("net_r", NUMERIC),
        sa.Column("trade_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("win_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("gross_win", NUMERIC, nullable=False, server_default="0"),
        sa.Column("gross_loss", NUMERIC, nullable=False, server_default="0"),
        sa.Column("high_water_mark", NUMERIC),
        sa.Column("dd_remaining", NUMERIC),
        *_user_scoped_columns(),
    )
    op.create_index("ix_daily_stat_user_id", "daily_stat", ["user_id"])


def downgrade() -> None:
    op.drop_table("daily_stat")
    op.drop_table("journal_entry")
    op.drop_table("attachment")
    op.drop_table("trade_tag")
    op.drop_table("tag")
    op.drop_table("trade_rule_check")
    op.drop_table("execution")
    op.drop_table("trade")
    op.drop_table("import_batch")
    op.drop_table("econ_event")
    op.drop_table("playbook_rule")
    op.drop_table("playbook")
    op.drop_table("account")
    op.drop_table("instrument")
    op.drop_table("prop_ruleset")
