from decimal import Decimal

from sqlalchemy import Integer, Numeric, String, Time
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TimestampMixin, UserScopedMixin, sa_enum
from app.models.enums import InstrumentKind


class Instrument(Base, UserScopedMixin, TimestampMixin):
    """Instrument reference data — seeded via migration, user-editable (PRD §2.3)."""

    __tablename__ = "instrument"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    root_symbol: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[InstrumentKind] = mapped_column(sa_enum(InstrumentKind, "instrument_kind"))
    exchange: Mapped[str] = mapped_column(String(40))
    currency: Mapped[str] = mapped_column(String(3))

    point_value: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    tick_size: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    qty_unit: Mapped[str] = mapped_column(String(20))

    session_tz: Mapped[str] = mapped_column(String(60), default="America/New_York")
    day_roll_time: Mapped[str] = mapped_column(Time)

    # [1.1] PRD §3 — groups instruments (GC+MGC, NQ+MNQ) for the concurrent
    # correlated-exposure check on the prop account health screen. Null means
    # "no correlated sibling to worry about" rather than "uncorrelated with everything".
    correlation_group: Mapped[str | None] = mapped_column(String(40), index=True)
