import datetime as dt
from zoneinfo import ZoneInfo

import pytest

from app.models.enums import Session
from app.services.session import determine_session, determine_session_date, to_exchange_local

NY = ZoneInfo("America/New_York")
FUTURES_ROLL = dt.time(18, 0)
FOREX_ROLL = dt.time(17, 0)


def ny(year, month, day, hour, minute=0) -> dt.datetime:
    """Builds a UTC-instant datetime from ET wall-clock time, letting zoneinfo
    resolve the correct UTC offset for that date (handles DST automatically —
    this is the whole point of not hardcoding UTC-4/UTC-5)."""
    local = dt.datetime(year, month, day, hour, minute, tzinfo=NY)
    return local.astimezone(dt.timezone.utc)


# ---------------------------------------------------------------------------
# PRD §2.6 — 18:00 ET (futures) / 17:00 ET (forex) trading-day boundary
# ---------------------------------------------------------------------------


def test_futures_trade_before_roll_stays_same_session_date():
    entry = ny(2026, 3, 2, 17, 59)  # Monday 17:59 ET
    assert determine_session_date(entry, FUTURES_ROLL) == dt.date(2026, 3, 2)


def test_futures_trade_at_roll_belongs_to_next_day():
    """PRD §2.6 worked example: a trade at 19:00 Monday belongs to Tuesday's session."""
    entry = ny(2026, 3, 2, 19, 0)  # Monday 19:00 ET
    assert determine_session_date(entry, FUTURES_ROLL) == dt.date(2026, 3, 3)


def test_futures_trade_exactly_at_18_00_rolls_to_next_day():
    entry = ny(2026, 3, 2, 18, 0)
    assert determine_session_date(entry, FUTURES_ROLL) == dt.date(2026, 3, 3)


def test_futures_trade_one_minute_before_18_00_stays():
    entry = ny(2026, 3, 2, 17, 59)
    assert determine_session_date(entry, FUTURES_ROLL) == dt.date(2026, 3, 2)


def test_forex_rolls_one_hour_earlier_than_futures():
    entry = ny(2026, 3, 2, 17, 0)
    assert determine_session_date(entry, FOREX_ROLL) == dt.date(2026, 3, 3)
    assert determine_session_date(entry, FUTURES_ROLL) == dt.date(2026, 3, 2)  # not yet rolled for futures


# ---------------------------------------------------------------------------
# DST transitions — America/New_York, both directions (PRD §7)
# 2026: spring-forward Mar 8 (2:00am -> 3:00am, EST->EDT); fall-back Nov 1
# (2:00am -> 1:00am, EDT->EST).
# ---------------------------------------------------------------------------


def test_18_00_boundary_holds_across_spring_forward():
    day_before = ny(2026, 3, 7, 17, 59)  # still EST (UTC-5)
    day_of = ny(2026, 3, 8, 17, 59)  # now EDT (UTC-4), after the 2am jump
    assert determine_session_date(day_before, FUTURES_ROLL) == dt.date(2026, 3, 7)
    assert determine_session_date(day_of, FUTURES_ROLL) == dt.date(2026, 3, 8)

    # the UTC offset shifted by an hour overnight, but local wall-clock 18:00
    # still rolls the session date on both sides of the transition
    assert determine_session_date(ny(2026, 3, 7, 18, 0), FUTURES_ROLL) == dt.date(2026, 3, 8)
    assert determine_session_date(ny(2026, 3, 8, 18, 0), FUTURES_ROLL) == dt.date(2026, 3, 9)


def test_18_00_boundary_holds_across_fall_back():
    day_before = ny(2026, 10, 31, 17, 59)  # still EDT (UTC-4)
    day_of = ny(2026, 11, 1, 17, 59)  # now EST (UTC-5), after the 2am->1am fold
    assert determine_session_date(day_before, FUTURES_ROLL) == dt.date(2026, 10, 31)
    assert determine_session_date(day_of, FUTURES_ROLL) == dt.date(2026, 11, 1)

    assert determine_session_date(ny(2026, 10, 31, 18, 0), FUTURES_ROLL) == dt.date(2026, 11, 1)
    assert determine_session_date(ny(2026, 11, 1, 18, 0), FUTURES_ROLL) == dt.date(2026, 11, 2)


def test_utc_offset_actually_changed_across_spring_forward():
    """Sanity check that the fixture is really exercising a DST change and
    not accidentally comparing two dates with the same UTC offset."""
    before = ny(2026, 3, 7, 18, 0)
    after = ny(2026, 3, 8, 18, 0)
    assert to_exchange_local(before).utcoffset() == dt.timedelta(hours=-5)
    assert to_exchange_local(after).utcoffset() == dt.timedelta(hours=-4)


def test_utc_offset_actually_changed_across_fall_back():
    before = ny(2026, 10, 31, 18, 0)
    after = ny(2026, 11, 1, 18, 0)
    assert to_exchange_local(before).utcoffset() == dt.timedelta(hours=-4)
    assert to_exchange_local(after).utcoffset() == dt.timedelta(hours=-5)


# ---------------------------------------------------------------------------
# DST transitions — southern hemisphere (PRD §7: "in both hemispheres").
# Sydney DST runs in the opposite direction (starts October, ends April),
# which would break any logic that assumed "spring forward happens in March".
# Not a market this app trades — this is a generality check on the pure
# to_exchange_local/determine_session_date functions themselves.
# ---------------------------------------------------------------------------


def test_dst_logic_generalises_to_southern_hemisphere_zone():
    sydney = ZoneInfo("Australia/Sydney")
    roll = dt.time(18, 0)

    def syd(year, month, day, hour, minute=0):
        return dt.datetime(year, month, day, hour, minute, tzinfo=sydney).astimezone(dt.timezone.utc)

    # 2026 Sydney DST: starts Oct 4 (2:00am -> 3:00am), ends Apr 5 (3:00am -> 2:00am)
    before = syd(2026, 10, 3, 18, 0)
    after = syd(2026, 10, 4, 18, 0)
    assert to_exchange_local(before, "Australia/Sydney").utcoffset() != to_exchange_local(
        after, "Australia/Sydney"
    ).utcoffset()
    assert determine_session_date(before, roll, exchange_tz="Australia/Sydney") == dt.date(2026, 10, 4)
    assert determine_session_date(after, roll, exchange_tz="Australia/Sydney") == dt.date(2026, 10, 5)


# ---------------------------------------------------------------------------
# Session tagging (PRD §2.6 table)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "hour,minute,expected",
    [
        (19, 0, Session.ASIA),
        (23, 30, Session.ASIA),
        (0, 0, Session.ASIA),
        (2, 59, Session.ASIA),
        (3, 0, Session.LONDON),
        (7, 59, Session.LONDON),
        (8, 0, Session.LONDON_NY_OVERLAP),
        (9, 29, Session.LONDON_NY_OVERLAP),
        (9, 30, Session.NY_AM),
        (11, 59, Session.NY_AM),
        (12, 0, Session.NY_PM),
        (16, 59, Session.NY_PM),
        (17, 0, None),  # PRD table leaves 17:00-19:00 ET uncovered
        (18, 59, None),
    ],
)
def test_session_tag_boundaries(hour, minute, expected):
    entry = ny(2026, 6, 10, hour, minute)  # arbitrary Wednesday, EDT
    assert determine_session(entry) == expected


def test_session_naive_datetime_rejected():
    with pytest.raises(ValueError):
        determine_session(dt.datetime(2026, 1, 1, 10, 0))
