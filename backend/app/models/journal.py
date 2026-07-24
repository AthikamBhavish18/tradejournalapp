import datetime as dt

from sqlalchemy import Date, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TimestampMixin, UserScopedMixin, sa_enum
from app.models.enums import JournalKind


class JournalEntry(Base, UserScopedMixin, TimestampMixin):
    __tablename__ = "journal_entry"
    __table_args__ = (UniqueConstraint("account_id", "entry_date", "kind", name="uq_journal_entry_account_date_kind"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("account.id"), index=True)
    entry_date: Mapped[dt.date] = mapped_column(Date)
    kind: Mapped[JournalKind] = mapped_column(sa_enum(JournalKind, "journal_kind"))
    content: Mapped[str | None] = mapped_column(Text)
    mood: Mapped[str | None] = mapped_column(String(40))
    market_conditions: Mapped[str | None] = mapped_column(Text)
