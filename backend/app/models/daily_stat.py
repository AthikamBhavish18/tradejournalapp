import datetime as dt
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Integer, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import UserScopedMixin

NUMERIC = Numeric(20, 8)


class DailyStat(Base, UserScopedMixin):
    """Materialised rollup refreshed on trade close and import (PRD §2.7).

    Read directly by the calendar heatmap and prop drawdown tracker — never
    recomputed from raw trades on page load.
    """

    __tablename__ = "daily_stat"

    account_id: Mapped[int] = mapped_column(ForeignKey("account.id"), primary_key=True)
    session_date: Mapped[dt.date] = mapped_column(Date, primary_key=True)

    net_pnl: Mapped[Decimal] = mapped_column(NUMERIC, default=0)
    net_r: Mapped[Decimal | None] = mapped_column(NUMERIC)
    trade_count: Mapped[int] = mapped_column(Integer, default=0)
    win_count: Mapped[int] = mapped_column(Integer, default=0)
    gross_win: Mapped[Decimal] = mapped_column(NUMERIC, default=0)
    gross_loss: Mapped[Decimal] = mapped_column(NUMERIC, default=0)
    high_water_mark: Mapped[Decimal | None] = mapped_column(NUMERIC)
    dd_remaining: Mapped[Decimal | None] = mapped_column(NUMERIC)
