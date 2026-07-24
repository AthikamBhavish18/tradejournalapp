import datetime as dt
from decimal import Decimal

from pydantic import BaseModel

from app.models.enums import Session as SessionTag
from app.models.enums import TradeStatus
from app.schemas.common import ORMModel


class TradeUpdate(BaseModel):
    """Only the user-editable slice of a trade — everything else is computed
    by trade_sync.py and must never be accepted as direct input (PRD §2.1)."""

    initial_stop: Decimal | None = None
    planned_entry: Decimal | None = None
    planned_target: Decimal | None = None
    playbook_id: int | None = None
    confidence: int | None = None
    notes: str | None = None


class TradeVoid(BaseModel):
    """[1.1] PRD §2.1 — void a busted fill / fat-fingered entry without deleting it."""

    void_reason: str


class TradeRead(ORMModel):
    id: int
    account_id: int
    instrument_id: int
    root_symbol: str
    contract_symbol: str
    direction: int
    status: TradeStatus
    void_reason: str | None

    opened_at: dt.datetime
    closed_at: dt.datetime | None
    session_date: dt.date | None
    session: SessionTag | None

    max_quantity: Decimal
    avg_entry: Decimal
    avg_exit: Decimal | None

    planned_entry: Decimal | None
    initial_stop: Decimal | None
    planned_target: Decimal | None
    entry_slippage_ticks: Decimal | None
    entry_slippage_r: Decimal | None

    gross_pnl: Decimal | None
    fees: Decimal | None
    pnl_native: Decimal | None
    fx_rate_used: Decimal
    pnl_account: Decimal | None
    r_multiple: Decimal | None

    hold_seconds: int | None
    playbook_id: int | None
    confidence: int | None
    near_econ_event_id: int | None
    notes: str | None
