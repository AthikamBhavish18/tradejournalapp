import datetime as dt
from decimal import Decimal

from app.analytics.what_if import TradeForWhatIf, simulate_what_if

UTC = dt.timezone.utc


def trade(trade_id, closed_at, pnl, r, session=None, broke_rule=None):
    return TradeForWhatIf(
        trade_id=trade_id,
        closed_at=closed_at,
        pnl_account=Decimal(str(pnl)),
        r_multiple=Decimal(str(r)) if r is not None else None,
        session=session,
        broke_rule=broke_rule,
    )


def test_empty_input():
    result = simulate_what_if([])
    assert result.actual == []
    assert result.simulated == []
    assert result.excluded_trade_count == 0


def test_no_filters_actual_equals_simulated():
    trades = [
        trade(1, dt.datetime(2026, 6, 1, tzinfo=UTC), 100, 1.0),
        trade(2, dt.datetime(2026, 6, 2, tzinfo=UTC), -50, -0.5),
    ]
    result = simulate_what_if(trades)
    assert result.excluded_trade_count == 0
    assert [p.cumulative_pnl for p in result.actual] == [100.0, 50.0]
    assert [p.cumulative_pnl for p in result.simulated] == [100.0, 50.0]


def test_excludes_by_session():
    trades = [
        trade(1, dt.datetime(2026, 6, 1, tzinfo=UTC), 100, 1.0, session="LONDON"),
        trade(2, dt.datetime(2026, 6, 2, tzinfo=UTC), -200, -2.0, session="ASIA"),
        trade(3, dt.datetime(2026, 6, 3, tzinfo=UTC), 50, 0.5, session="LONDON"),
    ]
    result = simulate_what_if(trades, exclude_sessions={"ASIA"})
    assert result.excluded_trade_count == 1
    assert [p.trade_id for p in result.simulated] == [1, 3]
    assert result.simulated[-1].cumulative_pnl == 150.0
    # actual is untouched
    assert [p.trade_id for p in result.actual] == [1, 2, 3]


def test_excludes_rule_breaking_trades():
    trades = [
        trade(1, dt.datetime(2026, 6, 1, tzinfo=UTC), 100, 1.0, broke_rule=False),
        trade(2, dt.datetime(2026, 6, 2, tzinfo=UTC), -300, -3.0, broke_rule=True),
        trade(3, dt.datetime(2026, 6, 3, tzinfo=UTC), 50, 0.5, broke_rule=None),
    ]
    result = simulate_what_if(trades, exclude_rule_breaking=True)
    assert result.excluded_trade_count == 1
    assert [p.trade_id for p in result.simulated] == [1, 3]


def test_unreviewed_trades_never_excluded_by_rule_filter():
    trades = [trade(1, dt.datetime(2026, 6, 1, tzinfo=UTC), 100, 1.0, broke_rule=None)]
    result = simulate_what_if(trades, exclude_rule_breaking=True)
    assert result.excluded_trade_count == 0


def test_combines_both_filters():
    trades = [
        trade(1, dt.datetime(2026, 6, 1, tzinfo=UTC), 100, 1.0, session="ASIA", broke_rule=False),
        trade(2, dt.datetime(2026, 6, 2, tzinfo=UTC), -300, -3.0, session="LONDON", broke_rule=True),
        trade(3, dt.datetime(2026, 6, 3, tzinfo=UTC), 50, 0.5, session="LONDON", broke_rule=False),
    ]
    result = simulate_what_if(trades, exclude_sessions={"ASIA"}, exclude_rule_breaking=True)
    assert result.excluded_trade_count == 2
    assert [p.trade_id for p in result.simulated] == [3]


def test_sorts_by_closed_at_regardless_of_input_order():
    t1 = trade(1, dt.datetime(2026, 6, 1, tzinfo=UTC), 100, 1.0)
    t2 = trade(2, dt.datetime(2026, 6, 2, tzinfo=UTC), 50, 0.5)
    result = simulate_what_if([t2, t1])
    assert [p.trade_id for p in result.actual] == [1, 2]


def test_null_r_multiple_treated_as_zero_in_cumulative_r():
    trades = [
        trade(1, dt.datetime(2026, 6, 1, tzinfo=UTC), 100, None),
        trade(2, dt.datetime(2026, 6, 2, tzinfo=UTC), 50, 1.0),
    ]
    result = simulate_what_if(trades)
    assert result.actual[0].cumulative_r == 0.0
    assert result.actual[1].cumulative_r == 1.0
