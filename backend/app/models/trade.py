import datetime as dt
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import TimestampMixin, UserScopedMixin, sa_enum
from app.models.enums import Session as SessionTag
from app.models.enums import TradeStatus

NUMERIC = Numeric(20, 8)


class Trade(Base, UserScopedMixin, TimestampMixin):
    """A derived grouping of executions on one contract, flat to flat (PRD §2.1).

    Every value below except identity/status/timestamps is computed by
    services.grouping / services.pnl — never accepted as direct user input.
    """

    __tablename__ = "trade"
    __table_args__ = (
        CheckConstraint("direction IN (1, -1)", name="ck_trade_direction"),
        Index("ix_trade_account_session_date", "account_id", "session_date"),
        Index("ix_trade_root_symbol", "root_symbol"),
        Index("ix_trade_session", "session"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("account.id"), index=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instrument.id"), index=True)
    root_symbol: Mapped[str] = mapped_column(String(20))
    contract_symbol: Mapped[str] = mapped_column(String(20))
    direction: Mapped[int] = mapped_column(Integer)  # +1 long, -1 short

    status: Mapped[TradeStatus] = mapped_column(sa_enum(TradeStatus, "trade_status"), default=TradeStatus.OPEN)
    void_reason: Mapped[str | None] = mapped_column(Text)  # [1.1] required when status = voided

    opened_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    session_date: Mapped[dt.date | None] = mapped_column(Date)
    session: Mapped[SessionTag | None] = mapped_column(sa_enum(SessionTag, "session_tag"))

    max_quantity: Mapped[Decimal] = mapped_column(NUMERIC)
    avg_entry: Mapped[Decimal] = mapped_column(NUMERIC)
    avg_exit: Mapped[Decimal | None] = mapped_column(NUMERIC)

    planned_entry: Mapped[Decimal | None] = mapped_column(NUMERIC)  # [1.1] PRD §2.3
    initial_stop: Mapped[Decimal | None] = mapped_column(NUMERIC)
    planned_target: Mapped[Decimal | None] = mapped_column(NUMERIC)

    # [1.1] PRD §2.3 — execution-quality tracking, null unless planned_entry is set
    entry_slippage_ticks: Mapped[Decimal | None] = mapped_column(NUMERIC)
    entry_slippage_r: Mapped[Decimal | None] = mapped_column(NUMERIC)

    gross_pnl: Mapped[Decimal | None] = mapped_column(NUMERIC)
    fees: Mapped[Decimal | None] = mapped_column(NUMERIC)
    pnl_native: Mapped[Decimal | None] = mapped_column(NUMERIC)
    fx_rate_used: Mapped[Decimal] = mapped_column(NUMERIC, default=1)
    pnl_account: Mapped[Decimal | None] = mapped_column(NUMERIC)
    r_multiple: Mapped[Decimal | None] = mapped_column(NUMERIC)  # null if no initial_stop — never estimated

    mfe_price: Mapped[Decimal | None] = mapped_column(NUMERIC)
    mae_price: Mapped[Decimal | None] = mapped_column(NUMERIC)
    hold_seconds: Mapped[int | None] = mapped_column(Integer)

    playbook_id: Mapped[int | None] = mapped_column(ForeignKey("playbook.id"))
    confidence: Mapped[int | None] = mapped_column(Integer)
    near_econ_event_id: Mapped[int | None] = mapped_column(ForeignKey("econ_event.id"))  # [1.1] PRD §2.6
    notes: Mapped[str | None] = mapped_column(Text)

    executions: Mapped[list["Execution"]] = relationship(  # noqa: F821
        "Execution", backref="trade", foreign_keys="Execution.trade_id"
    )
