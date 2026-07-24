import datetime as dt

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TimestampMixin, sa_enum
from app.models.enums import EventImpact


class EconEvent(Base, TimestampMixin):
    """[1.1] PRD §2.6 — seed table for economic calendar tagging (FOMC, NFP, CPI, ...).

    Not user-scoped: the calendar is shared reference data, not journal content.
    """

    __tablename__ = "econ_event"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(60))
    impact: Mapped[EventImpact] = mapped_column(sa_enum(EventImpact, "event_impact"))
    scheduled_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), index=True)
