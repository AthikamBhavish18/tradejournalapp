import datetime as dt
from decimal import Decimal

from pydantic import BaseModel

from app.models.enums import InstrumentKind
from app.schemas.common import ORMModel


class InstrumentUpdate(BaseModel):
    """PRD §2.3: instrument reference data is user-editable — exchanges change contract specs."""

    name: str | None = None
    exchange: str | None = None
    currency: str | None = None
    point_value: Decimal | None = None
    tick_size: Decimal | None = None
    qty_unit: str | None = None
    session_tz: str | None = None
    day_roll_time: dt.time | None = None
    correlation_group: str | None = None


class InstrumentRead(ORMModel):
    id: int
    root_symbol: str
    name: str
    kind: InstrumentKind
    exchange: str
    currency: str
    point_value: Decimal
    tick_size: Decimal
    qty_unit: str
    session_tz: str
    day_roll_time: dt.time
    correlation_group: str | None
