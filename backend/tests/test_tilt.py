import datetime as dt
from decimal import Decimal

from app.analytics.tilt import TradeForTilt, detect_tilt

UTC = dt.timezone.utc


def trade(trade_id, opened_at, closed_at, pnl, qty):
    return TradeForTilt(
        trade_id=trade_id, opened_at=opened_at, closed_at=closed_at, pnl_account=Decimal(str(pnl)), max_quantity=Decimal(str(qty))
    )


def test_empty_input():
    assert detect_tilt([]) == []


def test_first_trade_never_flagged():
    trades = [trade(1, dt.datetime(2026, 6, 1, 9, tzinfo=UTC), dt.datetime(2026, 6, 1, 9, 30, tzinfo=UTC), 100, 1)]
    flags = detect_tilt(trades)
    assert flags[0].revenge_flag is False
    assert flags[0].consecutive_loss_flag is False
    assert flags[0].minutes_since_prior_loss is None


def test_revenge_flag_requires_recent_loss_and_above_average_size():
    # trade 1: loss, qty 1. trade 2: entered 5 min later, qty 3 (avg is (1+3)/2=2, so 3 > avg) -> revenge
    t1 = trade(1, dt.datetime(2026, 6, 1, 9, 0, tzinfo=UTC), dt.datetime(2026, 6, 1, 9, 10, tzinfo=UTC), -100, 1)
    t2 = trade(2, dt.datetime(2026, 6, 1, 9, 15, tzinfo=UTC), dt.datetime(2026, 6, 1, 9, 20, tzinfo=UTC), 50, 3)
    flags = detect_tilt([t1, t2], revenge_window_minutes=15)
    assert flags[1].revenge_flag is True
    assert flags[1].minutes_since_prior_loss == 5.0


def test_revenge_flag_false_when_outside_window():
    t1 = trade(1, dt.datetime(2026, 6, 1, 9, 0, tzinfo=UTC), dt.datetime(2026, 6, 1, 9, 10, tzinfo=UTC), -100, 1)
    t2 = trade(2, dt.datetime(2026, 6, 1, 10, 0, tzinfo=UTC), dt.datetime(2026, 6, 1, 10, 5, tzinfo=UTC), 50, 5)
    flags = detect_tilt([t1, t2], revenge_window_minutes=15)
    assert flags[1].revenge_flag is False


def test_revenge_flag_false_when_size_not_above_average():
    # both trades same size -> new trade's size is never "above average"
    t1 = trade(1, dt.datetime(2026, 6, 1, 9, 0, tzinfo=UTC), dt.datetime(2026, 6, 1, 9, 10, tzinfo=UTC), -100, 2)
    t2 = trade(2, dt.datetime(2026, 6, 1, 9, 12, tzinfo=UTC), dt.datetime(2026, 6, 1, 9, 20, tzinfo=UTC), 50, 2)
    flags = detect_tilt([t1, t2], revenge_window_minutes=15)
    assert flags[1].revenge_flag is False


def test_revenge_flag_false_when_prior_trade_was_a_win():
    t1 = trade(1, dt.datetime(2026, 6, 1, 9, 0, tzinfo=UTC), dt.datetime(2026, 6, 1, 9, 10, tzinfo=UTC), 100, 1)
    t2 = trade(2, dt.datetime(2026, 6, 1, 9, 12, tzinfo=UTC), dt.datetime(2026, 6, 1, 9, 20, tzinfo=UTC), 50, 5)
    flags = detect_tilt([t1, t2], revenge_window_minutes=15)
    assert flags[1].revenge_flag is False


def test_a_win_between_an_old_loss_and_the_next_trade_breaks_the_revenge_pattern():
    # loss, then a QUICK win, then a big trade right after the win — not revenge,
    # because the *immediately preceding* trade was a win, not the older loss.
    t1 = trade(1, dt.datetime(2026, 6, 1, 9, 0, tzinfo=UTC), dt.datetime(2026, 6, 1, 9, 5, tzinfo=UTC), -100, 1)
    t2 = trade(2, dt.datetime(2026, 6, 1, 9, 6, tzinfo=UTC), dt.datetime(2026, 6, 1, 9, 8, tzinfo=UTC), 20, 1)
    t3 = trade(3, dt.datetime(2026, 6, 1, 9, 9, tzinfo=UTC), dt.datetime(2026, 6, 1, 9, 15, tzinfo=UTC), 50, 5)
    flags = detect_tilt([t1, t2, t3], revenge_window_minutes=15)
    assert flags[2].revenge_flag is False


def test_consecutive_loss_flag_after_threshold():
    base = dt.datetime(2026, 6, 1, 9, 0, tzinfo=UTC)
    trades = [
        trade(1, base, base + dt.timedelta(minutes=5), -50, 1),
        trade(2, base + dt.timedelta(hours=1), base + dt.timedelta(hours=1, minutes=5), -50, 1),
        trade(3, base + dt.timedelta(hours=2), base + dt.timedelta(hours=2, minutes=5), -50, 1),
        trade(4, base + dt.timedelta(hours=3), base + dt.timedelta(hours=3, minutes=5), 100, 1),
    ]
    flags = detect_tilt(trades, consecutive_loss_threshold=3)
    assert [f.consecutive_loss_flag for f in flags] == [False, False, False, True]
    assert flags[3].consecutive_losses_before == 3


def test_consecutive_losses_reset_after_a_win():
    base = dt.datetime(2026, 6, 1, 9, 0, tzinfo=UTC)
    trades = [
        trade(1, base, base + dt.timedelta(minutes=5), -50, 1),
        trade(2, base + dt.timedelta(hours=1), base + dt.timedelta(hours=1, minutes=5), -50, 1),
        trade(3, base + dt.timedelta(hours=2), base + dt.timedelta(hours=2, minutes=5), 100, 1),  # win resets streak
        trade(4, base + dt.timedelta(hours=3), base + dt.timedelta(hours=3, minutes=5), -50, 1),
    ]
    flags = detect_tilt(trades, consecutive_loss_threshold=2)
    assert flags[3].consecutive_losses_before == 0
    assert flags[3].consecutive_loss_flag is False


def test_sorts_input_by_opened_at_regardless_of_list_order():
    base = dt.datetime(2026, 6, 1, 9, 0, tzinfo=UTC)
    t1 = trade(1, base, base + dt.timedelta(minutes=5), -50, 1)
    t2 = trade(2, base + dt.timedelta(minutes=6), base + dt.timedelta(minutes=10), 50, 5)
    flags = detect_tilt([t2, t1])  # reversed input order
    by_id = {f.trade_id: f for f in flags}
    assert by_id[2].revenge_flag is True
