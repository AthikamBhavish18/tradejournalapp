import datetime as dt
from decimal import Decimal

from pydantic import BaseModel

from app.models.enums import Side
from app.schemas.common import ORMModel


class ExecutionCreate(BaseModel):
    """Raw execution CRUD (PRD §2.1: one fill, immutable once inserted)."""

    account_id: int
    instrument_id: int
    contract_symbol: str
    side: Side
    quantity: Decimal
    price: Decimal
    executed_at: dt.datetime
    fee: Decimal = Decimal(0)
    commission: Decimal = Decimal(0)
    external_id: str | None = None


class ManualEntryCreate(BaseModel):
    """PRD §5.1 — keyboard-first manual entry: symbol, side, qty, entry, stop, target.

    Creates one opening execution and stashes the trader's plan (stop/target,
    and optionally a planned entry distinct from the actual fill — PRD §2.3
    [1.1] slippage tracking) onto the trade it lands on.
    """

    account_id: int
    instrument_id: int
    contract_symbol: str
    side: Side
    quantity: Decimal
    price: Decimal
    executed_at: dt.datetime | None = None  # defaults to now
    initial_stop: Decimal | None = None
    planned_target: Decimal | None = None
    planned_entry: Decimal | None = None  # if omitted, defaults to `price` (you got the fill you planned)


class ExecutionRead(ORMModel):
    id: int
    account_id: int
    instrument_id: int
    contract_symbol: str
    side: Side
    quantity: Decimal
    price: Decimal
    executed_at: dt.datetime
    fee: Decimal
    commission: Decimal
    external_id: str | None
    trade_id: int | None
