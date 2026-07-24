"""Trading-day and session assignment — PRD §2.6.

This is where journals quietly break: both markets run nearly 24 hours, so
calendar date is not session date. Everything here operates on
timezone-aware UTC datetimes and converts to the exchange timezone with
`zoneinfo` (stdlib, not pytz, per §2.6) — which is what makes the 18:00/17:00
ET boundaries DST-safe for free: a `ZoneInfo("America/New_York")` conversion
always reads "18:00" as 6pm local wall-clock time, whether that's EST or
EDT, without any manual offset bookkeeping.
"""

from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

from app.models.enums import Session

EXCHANGE_TZ_DEFAULT = "America/New_York"

# PRD §2.6 — auto-assigned from entry time, configurable. Represented as
# half-open [start, end) windows in exchange-local time; ASIA wraps midnight.
# Note the table leaves 17:00-19:00 ET uncovered (CME's maintenance-break
# adjacent window) — that gap is intentional, not a bug: a trade entered
# there gets session = None rather than a fabricated label.
_SESSION_WINDOWS: list[tuple[Session, dt.time, dt.time]] = [
    (Session.ASIA, dt.time(19, 0), dt.time(3, 0)),
    (Session.LONDON, dt.time(3, 0), dt.time(8, 0)),
    (Session.LONDON_NY_OVERLAP, dt.time(8, 0), dt.time(9, 30)),
    (Session.NY_AM, dt.time(9, 30), dt.time(12, 0)),
    (Session.NY_PM, dt.time(12, 0), dt.time(17, 0)),
]


def _require_aware(value: dt.datetime) -> None:
    if value.tzinfo is None:
        raise ValueError("timestamp must be timezone-aware UTC (PRD §2.6: no naive datetimes)")


def to_exchange_local(value: dt.datetime, exchange_tz: str = EXCHANGE_TZ_DEFAULT) -> dt.datetime:
    _require_aware(value)
    return value.astimezone(ZoneInfo(exchange_tz))


def determine_session_date(
    entry_at: dt.datetime,
    day_roll_time: dt.time,
    exchange_tz: str = EXCHANGE_TZ_DEFAULT,
) -> dt.date:
    """PRD §2.6: CME futures roll 18:00 ET, spot forex rolls 17:00 ET.

    `day_roll_time` is read from `instrument.day_roll_time` rather than
    hardcoded here, since it's user-editable reference data (§2.3).
    A trade at or after the roll time belongs to the *next* calendar day's
    session — e.g. 19:00 Monday (>= 18:00 roll) belongs to Tuesday.
    """
    local = to_exchange_local(entry_at, exchange_tz)
    session_date = local.date()
    if local.timetz().replace(tzinfo=None) >= day_roll_time:
        session_date += dt.timedelta(days=1)
    return session_date


def determine_session(entry_at: dt.datetime, exchange_tz: str = EXCHANGE_TZ_DEFAULT) -> Session | None:
    """PRD §2.6 session table. Returns None in the uncovered 17:00-19:00 ET gap."""
    local_time = to_exchange_local(entry_at, exchange_tz).timetz().replace(tzinfo=None)
    for tag, start, end in _SESSION_WINDOWS:
        if start <= end:
            if start <= local_time < end:
                return tag
        else:  # window wraps midnight (Asia)
            if local_time >= start or local_time < end:
                return tag
    return None
