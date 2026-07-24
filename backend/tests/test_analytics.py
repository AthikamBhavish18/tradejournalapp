import datetime as dt
from decimal import Decimal

from app.analytics.edge_report import build_edge_report, slice_by
from app.analytics.equity_curve import compute_equity_curve
from app.analytics.trades_frame import bucket_hold_time, build_trades_frame

UTC = dt.timezone.utc


def record(
    trade_id, root_symbol, session, direction, opened_at, closed_at, hold_seconds, r_multiple, pnl_account
):
    return dict(
        trade_id=trade_id, root_symbol=root_symbol, session=session, direction=direction,
        opened_at=opened_at, closed_at=closed_at, hold_seconds=hold_seconds,
        r_multiple=Decimal(str(r_multiple)) if r_multiple is not None else None,
        pnl_account=Decimal(str(pnl_account)) if pnl_account is not None else None,
    )


# ---------------------------------------------------------------------------
# trades_frame
# ---------------------------------------------------------------------------


def test_bucket_hold_time_boundaries():
    assert bucket_hold_time(None) is None
    assert bucket_hold_time(0) == "<5m"
    assert bucket_hold_time(299) == "<5m"
    assert bucket_hold_time(300) == "5-30m"
    assert bucket_hold_time(1799) == "5-30m"
    assert bucket_hold_time(1800) == "30m-2h"
    assert bucket_hold_time(7199) == "30m-2h"
    assert bucket_hold_time(7200) == "2h-1d"
    assert bucket_hold_time(86399) == "2h-1d"
    assert bucket_hold_time(86400) == ">1d"
    assert bucket_hold_time(10_000_000) == ">1d"


def test_build_trades_frame_empty_is_safe():
    df = build_trades_frame([])
    assert df.empty
    assert "day_of_week" in df.columns


def test_build_trades_frame_derives_dimensions():
    # 2026-06-10 is a Wednesday
    opened = dt.datetime(2026, 6, 10, 14, 30, tzinfo=UTC)
    closed = dt.datetime(2026, 6, 10, 15, 0, tzinfo=UTC)
    df = build_trades_frame([record(1, "NQ", "ny_am", 1, opened, closed, 1800, "2.5", "1000.00")])
    row = df.iloc[0]
    assert row["day_of_week"] == "Wednesday"
    assert row["hold_time_bucket"] == "30m-2h"
    assert row["direction_label"] == "long"
    assert bool(row["is_win"]) is True
    assert row["r_multiple"] == 2.5
    assert row["pnl_account"] == 1000.0


# ---------------------------------------------------------------------------
# edge_report
# ---------------------------------------------------------------------------


def test_slice_by_computes_aggregate_metrics():
    opened = dt.datetime(2026, 6, 10, 14, 30, tzinfo=UTC)
    records = [
        record(1, "NQ", "ny_am", 1, opened, opened, 600, "2.0", "800"),
        record(2, "NQ", "ny_am", 1, opened, opened, 600, "-1.0", "-400"),
        record(3, "GC", "london", -1, opened, opened, 600, "1.0", "200"),
    ]
    df = build_trades_frame(records)
    slices = slice_by(df, "root_symbol")
    by_key = {s.key: s for s in slices}

    nq = by_key["NQ"]
    assert nq.trade_count == 2
    assert nq.win_rate == 0.5
    assert nq.avg_r == 0.5  # (2.0 + -1.0) / 2
    assert nq.total_r == 1.0
    assert nq.expectancy == 200.0  # (800 + -400) / 2
    assert nq.low_confidence is True  # well under 20 trades

    gc = by_key["GC"]
    assert gc.trade_count == 1
    assert gc.win_rate == 1.0


def test_slice_by_low_confidence_flag_threshold():
    opened = dt.datetime(2026, 6, 10, 14, 30, tzinfo=UTC)
    records = [record(i, "NQ", "ny_am", 1, opened, opened, 600, "1.0", "100") for i in range(20)]
    df = build_trades_frame(records)
    slices = slice_by(df, "root_symbol")
    assert slices[0].trade_count == 20
    assert slices[0].low_confidence is False  # exactly at the threshold, not below it

    records_19 = records[:19]
    df19 = build_trades_frame(records_19)
    assert slice_by(df19, "root_symbol")[0].low_confidence is True


def test_slice_by_empty_frame_returns_empty_list():
    assert slice_by(build_trades_frame([]), "root_symbol") == []


def test_slice_by_rejects_unsupported_dimension():
    df = build_trades_frame([])
    try:
        slice_by(df, "not_a_real_dimension")
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_build_edge_report_covers_all_dimensions_by_default():
    opened = dt.datetime(2026, 6, 10, 14, 30, tzinfo=UTC)
    df = build_trades_frame([record(1, "NQ", "ny_am", 1, opened, opened, 600, "1.0", "100")])
    report = build_edge_report(df)
    assert set(report.keys()) == {"root_symbol", "session", "day_of_week", "hold_time_bucket", "direction_label"}
    assert report["root_symbol"][0].key == "NQ"


# ---------------------------------------------------------------------------
# equity_curve
# ---------------------------------------------------------------------------


def test_compute_equity_curve_cumulative_and_drawdown():
    opened = dt.datetime(2026, 6, 10, 14, 0, tzinfo=UTC)
    records = [
        record(1, "NQ", "ny_am", 1, opened, opened + dt.timedelta(hours=1), 3600, "2.0", "1000"),
        record(2, "NQ", "ny_am", 1, opened + dt.timedelta(days=1), opened + dt.timedelta(days=1, hours=1), 3600, "-1.0", "-400"),
        record(3, "NQ", "ny_am", 1, opened + dt.timedelta(days=2), opened + dt.timedelta(days=2, hours=1), 3600, "0.5", "200"),
    ]
    df = build_trades_frame(records)
    points = compute_equity_curve(df)
    assert len(points) == 3

    assert points[0].cumulative_pnl == 1000.0
    assert points[0].high_water_mark == 1000.0
    assert points[0].drawdown == 0.0

    assert points[1].cumulative_pnl == 600.0
    assert points[1].high_water_mark == 1000.0  # never descends
    assert points[1].drawdown == -400.0

    assert points[2].cumulative_pnl == 800.0
    assert points[2].high_water_mark == 1000.0
    assert points[2].drawdown == -200.0

    assert points[0].cumulative_r == 2.0
    assert points[1].cumulative_r == 1.0
    assert points[1].drawdown_r == -1.0


def test_compute_equity_curve_sorts_by_closed_at_regardless_of_input_order():
    opened = dt.datetime(2026, 6, 10, 14, 0, tzinfo=UTC)
    later = record(2, "NQ", "ny_am", 1, opened, opened + dt.timedelta(days=1), 3600, "1.0", "100")
    earlier = record(1, "NQ", "ny_am", 1, opened, opened, 3600, "1.0", "100")
    df = build_trades_frame([later, earlier])
    points = compute_equity_curve(df)
    assert [p.trade_id for p in points] == [1, 2]


def test_compute_equity_curve_empty_is_safe():
    assert compute_equity_curve(build_trades_frame([])) == []
