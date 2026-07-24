from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import TimestampMixin, UserScopedMixin


class Playbook(Base, UserScopedMixin, TimestampMixin):
    __tablename__ = "playbook"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    market: Mapped[str | None] = mapped_column(String(40))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    rules: Mapped[list["PlaybookRule"]] = relationship(
        back_populates="playbook", order_by="PlaybookRule.sort_order", cascade="all, delete-orphan"
    )


class PlaybookRule(Base, UserScopedMixin, TimestampMixin):
    __tablename__ = "playbook_rule"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    playbook_id: Mapped[int] = mapped_column(ForeignKey("playbook.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    playbook: Mapped["Playbook"] = relationship(back_populates="rules")


class TradeRuleCheck(Base):
    __tablename__ = "trade_rule_check"

    trade_id: Mapped[int] = mapped_column(ForeignKey("trade.id", ondelete="CASCADE"), primary_key=True)
    rule_id: Mapped[int] = mapped_column(ForeignKey("playbook_rule.id", ondelete="CASCADE"), primary_key=True)
    followed: Mapped[bool] = mapped_column(Boolean)
