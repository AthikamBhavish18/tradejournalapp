import datetime as dt
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Numeric, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TimestampMixin, UserScopedMixin, sa_enum
from app.models.enums import Side


class Execution(Base, UserScopedMixin, TimestampMixin):
    """One fill. Immutable once inserted — imported or manually entered (PRD §2.1)."""

    __tablename__ = "execution"
    __table_args__ = (
        UniqueConstraint("account_id", "external_id", name="uq_execution_account_external_id"),
        Index("ix_execution_account_symbol_time", "account_id", "contract_symbol", "executed_at"),
        # PRD §4 dedup fallback for rows with no external_id: a hash of
        # (account, symbol, side, qty, price, timestamp). Partial index so it
        # only bites rows that actually have a hash — external_id-bearing
        # rows leave this null and rely on the constraint above instead.
        Index(
            "uq_execution_account_dedupe_hash",
            "account_id",
            "dedupe_hash",
            unique=True,
            postgresql_where=text("dedupe_hash IS NOT NULL"),
            sqlite_where=text("dedupe_hash IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("account.id"), index=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instrument.id"), index=True)
    contract_symbol: Mapped[str] = mapped_column(String(20))
    side: Mapped[Side] = mapped_column(sa_enum(Side, "execution_side"))
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    price: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    executed_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    fee: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=0)
    commission: Mapped[Decimal] = mapped_column(Numeric(20, 8), default=0)
    external_id: Mapped[str | None] = mapped_column(String(120))
    dedupe_hash: Mapped[str | None] = mapped_column(String(64))  # PRD §4 — set only when external_id is absent
    import_batch_id: Mapped[int | None] = mapped_column(ForeignKey("import_batch.id"))
    # SET NULL, not CASCADE: executions are immutable and independent of a
    # trade's lifecycle — trade_sync.py always reassigns this on recompute,
    # but a deleted trade must never take its source fills down with it.
    trade_id: Mapped[int | None] = mapped_column(ForeignKey("trade.id", ondelete="SET NULL"), index=True)
