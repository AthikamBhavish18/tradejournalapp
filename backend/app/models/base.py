import datetime as dt
import enum
from typing import TypeVar

from sqlalchemy import DateTime
from sqlalchemy import Enum as SAEnum
from sqlalchemy import String, func
from sqlalchemy.orm import Mapped, mapped_column

# Single-user app today, but every table carries user_id from day one so that
# adding real multi-tenancy later (see PRD §8, Cognito) is a config change,
# not a migration touching every table.
DEFAULT_USER_ID = "00000000-0000-0000-0000-000000000001"

_E = TypeVar("_E", bound=enum.Enum)


def sa_enum(enum_cls: type[_E], name: str) -> SAEnum:
    """Stores/reads our str-Enum members by `.value` (e.g. "futures"), not the
    default `.name` ("FUTURES") SQLAlchemy's Enum type otherwise uses. Every
    enum column and the seed migration's raw inserts must agree on this, or
    reads silently succeed at write time and blow up with a LookupError the
    first time the row comes back — SQLite's write path tolerates the
    mismatch in a way that's easy to miss until a real read happens."""
    return SAEnum(
        enum_cls, name=name, native_enum=False, validate_strings=True, values_callable=lambda x: [e.value for e in x]
    )


class UserScopedMixin:
    user_id: Mapped[str] = mapped_column(String(36), default=DEFAULT_USER_ID, index=True)


class TimestampMixin:
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
