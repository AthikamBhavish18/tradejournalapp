"""seed instrument reference data (PRD §2.3 seed table)

Revision ID: df8b520ef5d7
Revises: 3fa1e386d4f6
Create Date: 2026-07-23

"""
import datetime as dt
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "df8b520ef5d7"
down_revision: Union[str, None] = "3fa1e386d4f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

instrument_table = sa.table(
    "instrument",
    sa.column("root_symbol", sa.String),
    sa.column("name", sa.String),
    sa.column("kind", sa.String),
    sa.column("exchange", sa.String),
    sa.column("currency", sa.String),
    sa.column("point_value", sa.Numeric),
    sa.column("tick_size", sa.Numeric),
    sa.column("qty_unit", sa.String),
    sa.column("session_tz", sa.String),
    sa.column("day_roll_time", sa.Time),
    sa.column("correlation_group", sa.String),
)

# CME futures trading day rolls 18:00 ET; spot forex rolls 17:00 ET (PRD §2.6).
FUTURES_ROLL = dt.time(18, 0)
FOREX_ROLL = dt.time(17, 0)

SEED_ROWS = [
    dict(
        root_symbol="GC", name="Gold Futures", kind="futures", exchange="COMEX", currency="USD",
        point_value=100, tick_size="0.10", qty_unit="contract", session_tz="America/New_York",
        day_roll_time=FUTURES_ROLL, correlation_group="GOLD",
    ),
    dict(
        root_symbol="MGC", name="Micro Gold Futures", kind="futures", exchange="COMEX", currency="USD",
        point_value=10, tick_size="0.10", qty_unit="contract", session_tz="America/New_York",
        day_roll_time=FUTURES_ROLL, correlation_group="GOLD",
    ),
    dict(
        root_symbol="NQ", name="E-mini Nasdaq-100 Futures", kind="futures", exchange="CME", currency="USD",
        point_value=20, tick_size="0.25", qty_unit="contract", session_tz="America/New_York",
        day_roll_time=FUTURES_ROLL, correlation_group="NASDAQ100",
    ),
    dict(
        root_symbol="MNQ", name="Micro E-mini Nasdaq-100 Futures", kind="futures", exchange="CME", currency="USD",
        point_value=2, tick_size="0.25", qty_unit="contract", session_tz="America/New_York",
        day_roll_time=FUTURES_ROLL, correlation_group="NASDAQ100",
    ),
    dict(
        root_symbol="EURUSD", name="Euro / U.S. Dollar", kind="forex", exchange="OTC", currency="USD",
        point_value=100000, tick_size="0.00001", qty_unit="lot", session_tz="America/New_York",
        day_roll_time=FOREX_ROLL, correlation_group=None,
    ),
    dict(
        root_symbol="GBPUSD", name="British Pound / U.S. Dollar", kind="forex", exchange="OTC", currency="USD",
        point_value=100000, tick_size="0.00001", qty_unit="lot", session_tz="America/New_York",
        day_roll_time=FOREX_ROLL, correlation_group=None,
    ),
    dict(
        root_symbol="USDJPY", name="U.S. Dollar / Japanese Yen", kind="forex", exchange="OTC", currency="JPY",
        point_value=100000, tick_size="0.001", qty_unit="lot", session_tz="America/New_York",
        day_roll_time=FOREX_ROLL, correlation_group=None,
    ),
    dict(
        root_symbol="XAUUSD", name="Gold Spot / U.S. Dollar", kind="forex", exchange="OTC", currency="USD",
        point_value=100, tick_size="0.01", qty_unit="lot", session_tz="America/New_York",
        day_roll_time=FOREX_ROLL, correlation_group="GOLD",
    ),
]


def upgrade() -> None:
    op.bulk_insert(instrument_table, SEED_ROWS)


def downgrade() -> None:
    conn = op.get_bind()
    symbols = tuple(row["root_symbol"] for row in SEED_ROWS)
    conn.execute(instrument_table.delete().where(instrument_table.c.root_symbol.in_(symbols)))
