import datetime as dt
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import TimestampMixin, UserScopedMixin, sa_enum
from app.models.enums import AccountKind, TrailingDdBasis

NUMERIC = Numeric(20, 8)


class PropRuleset(Base, UserScopedMixin, TimestampMixin):
    __tablename__ = "prop_ruleset"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    firm: Mapped[str] = mapped_column(String(120))

    trailing_dd_amount: Mapped[Decimal | None] = mapped_column(NUMERIC)
    trailing_dd_basis: Mapped[TrailingDdBasis | None] = mapped_column(sa_enum(TrailingDdBasis, "trailing_dd_basis"))
    trailing_locks_at_breakeven: Mapped[bool] = mapped_column(Boolean, default=False)

    daily_loss_limit: Mapped[Decimal | None] = mapped_column(NUMERIC)
    profit_target: Mapped[Decimal | None] = mapped_column(NUMERIC)
    consistency_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    max_contracts: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)

    accounts: Mapped[list["Account"]] = relationship(back_populates="prop_ruleset")


class Account(Base, UserScopedMixin, TimestampMixin):
    __tablename__ = "account"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    broker: Mapped[str] = mapped_column(String(120))
    kind: Mapped[AccountKind] = mapped_column(sa_enum(AccountKind, "account_kind"))
    currency: Mapped[str] = mapped_column(String(3))
    starting_balance: Mapped[Decimal] = mapped_column(NUMERIC)
    prop_ruleset_id: Mapped[int | None] = mapped_column(ForeignKey("prop_ruleset.id"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    # PRD §3 "known limitation": a post-hoc journal can't reconstruct true
    # intraday equity from closed trades alone, so the computed trailing-
    # drawdown distance is always an estimate. This lets the user reconcile
    # it against what their broker's dashboard actually shows.
    manual_drawdown_remaining: Mapped[Decimal | None] = mapped_column(NUMERIC)
    manual_drawdown_updated_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))

    prop_ruleset: Mapped[PropRuleset | None] = relationship(back_populates="accounts")
