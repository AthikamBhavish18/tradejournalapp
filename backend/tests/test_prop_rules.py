import datetime as dt
from decimal import Decimal

from app.services.prop_rules import (
    compute_consistency_status,
    compute_correlated_exposure,
    compute_daily_loss_status,
    compute_profit_target_status,
    compute_trailing_drawdown,
    find_contract_limit_violations,
)

D1 = dt.date(2026, 6, 1)
D2 = dt.date(2026, 6, 2)
D3 = dt.date(2026, 6, 3)


# ---------------------------------------------------------------------------
# Trailing drawdown
# ---------------------------------------------------------------------------


def test_trailing_drawdown_none_when_unconfigured():
    assert compute_trailing_drawdown([], Decimal(50000), None, False) is None


def test_trailing_drawdown_floor_trails_high_water_mark_and_never_descends():
    daily = [(D1, Decimal(1000)), (D2, Decimal(-400)), (D3, Decimal(200))]
    status = compute_trailing_drawdown(daily, Decimal(50000), Decimal(2000), False)
    assert status.high_water_mark == Decimal(51000)  # peak after day 1
    assert status.floor == Decimal(49000)  # 51000 - 2000, unaffected by the later drawdown
    assert status.current_equity == Decimal(50800)  # 50000 + 1000 - 400 + 200
    assert status.distance_to_floor == Decimal(1800)
    assert status.is_estimate is True


def test_trailing_drawdown_locks_at_breakeven():
    # high-water mark climbs well past starting_balance + trailing_dd_amount
    daily = [(D1, Decimal(10000))]
    status = compute_trailing_drawdown(daily, Decimal(50000), Decimal(2000), trailing_locks_at_breakeven=True)
    # natural floor would be 60000 - 2000 = 58000, well above starting_balance -> locks at 50000
    assert status.floor == Decimal(50000)


def test_trailing_drawdown_does_not_lock_before_reaching_breakeven():
    daily = [(D1, Decimal(500))]
    status = compute_trailing_drawdown(daily, Decimal(50000), Decimal(2000), trailing_locks_at_breakeven=True)
    # natural floor = 50500 - 2000 = 48500, below starting_balance -> not locked, trails normally
    assert status.floor == Decimal(48500)


def test_trailing_drawdown_breach_is_negative_distance():
    daily = [(D1, Decimal(1000)), (D2, Decimal(-3000))]
    status = compute_trailing_drawdown(daily, Decimal(50000), Decimal(2000), False)
    assert status.floor == Decimal(49000)
    assert status.current_equity == Decimal(48000)
    assert status.distance_to_floor == Decimal(-1000)  # breached


def test_trailing_drawdown_carries_manual_override():
    now = dt.datetime(2026, 6, 5, tzinfo=dt.timezone.utc)
    status = compute_trailing_drawdown(
        [], Decimal(50000), Decimal(2000), False, manual_override_remaining=Decimal(1500), manual_override_at=now
    )
    assert status.manual_override_remaining == Decimal(1500)
    assert status.manual_override_at == now


# ---------------------------------------------------------------------------
# Daily loss limit
# ---------------------------------------------------------------------------


def test_daily_loss_none_when_unconfigured():
    assert compute_daily_loss_status(D1, Decimal(-100), None) is None


def test_daily_loss_levels():
    limit = Decimal(1000)
    assert compute_daily_loss_status(D1, Decimal(100), limit).level == "ok"  # profitable day
    assert compute_daily_loss_status(D1, Decimal(-400), limit).level == "ok"  # 40% consumed
    assert compute_daily_loss_status(D1, Decimal(-500), limit).level == "warn_50"
    assert compute_daily_loss_status(D1, Decimal(-750), limit).level == "warn_75"
    assert compute_daily_loss_status(D1, Decimal(-1000), limit).level == "breached"
    assert compute_daily_loss_status(D1, Decimal(-1500), limit).level == "breached"


def test_daily_loss_pct_consumed_and_loss_today():
    status = compute_daily_loss_status(D1, Decimal(-600), Decimal(1000))
    assert status.loss_today == Decimal(600)
    assert status.pct_consumed == Decimal("0.6")


# ---------------------------------------------------------------------------
# Profit target
# ---------------------------------------------------------------------------


def test_profit_target_none_when_unconfigured():
    assert compute_profit_target_status(Decimal(1000), None) is None


def test_profit_target_progress():
    status = compute_profit_target_status(Decimal(1500), Decimal(3000))
    assert status.pct_complete == Decimal("0.5")


def test_profit_target_can_exceed_100_pct():
    status = compute_profit_target_status(Decimal(4000), Decimal(3000))
    assert status.pct_complete > 1


# ---------------------------------------------------------------------------
# Consistency rule
# ---------------------------------------------------------------------------


def test_consistency_none_when_unconfigured():
    assert compute_consistency_status([], None) is None


def test_consistency_compliant_when_no_profitable_days():
    status = compute_consistency_status([(D1, Decimal(-500))], Decimal(30))
    assert status.is_compliant is True
    assert status.worst_day_date is None


def test_consistency_flags_worst_offending_day_and_required_additional_profit():
    # day 1: +8000 (dominant), day 2: +1000, day 3: +1000 -> total profit 10000, worst = 80%
    daily = [(D1, Decimal(8000)), (D2, Decimal(1000)), (D3, Decimal(1000))]
    status = compute_consistency_status(daily, Decimal(30))
    assert status.worst_day_date == D1
    assert status.worst_day_profit == Decimal(8000)
    assert status.worst_day_pct == Decimal(80)
    assert status.is_compliant is False
    # 8000 / 0.30 - 10000 = 26666.67 - 10000 = 16666.67 additional profit needed elsewhere
    assert status.additional_profit_needed == (Decimal(8000) / Decimal("0.30")) - Decimal(10000)


def test_consistency_compliant_when_under_limit():
    daily = [(D1, Decimal(1000)), (D2, Decimal(1000)), (D3, Decimal(1000))]
    status = compute_consistency_status(daily, Decimal(50))
    assert status.is_compliant is True
    assert status.additional_profit_needed is None


def test_consistency_ignores_losing_days_in_total():
    daily = [(D1, Decimal(1000)), (D2, Decimal(-5000))]
    status = compute_consistency_status(daily, Decimal(90))
    assert status.total_profit == Decimal(1000)  # the loss doesn't inflate/deflate the profit base
    assert status.worst_day_pct == Decimal(100)


# ---------------------------------------------------------------------------
# Contract limits
# ---------------------------------------------------------------------------


def test_contract_limit_none_when_unconfigured():
    assert find_contract_limit_violations([(1, "NQ", Decimal(5))], None) == []


def test_contract_limit_flags_only_violating_trades():
    trades = [(1, "NQ", Decimal(3)), (2, "NQ", Decimal(10)), (3, "GC", Decimal(5))]
    violations = find_contract_limit_violations(trades, max_contracts=5)
    assert [v.trade_id for v in violations] == [2]
    assert violations[0].max_quantity == Decimal(10)
    assert violations[0].limit == Decimal(5)


def test_contract_limit_exact_limit_is_not_a_violation():
    trades = [(1, "NQ", Decimal(5))]
    assert find_contract_limit_violations(trades, max_contracts=5) == []


# ---------------------------------------------------------------------------
# [1.1] Correlated exposure
# ---------------------------------------------------------------------------


def test_correlated_exposure_requires_at_least_two_open_trades_in_a_group():
    single = [(1, "GOLD", Decimal(400))]
    assert compute_correlated_exposure(single) == []


def test_correlated_exposure_sums_risk_within_a_group():
    trades = [(1, "GOLD", Decimal(400)), (2, "GOLD", Decimal(300)), (3, "NASDAQ100", Decimal(500))]
    groups = compute_correlated_exposure(trades)
    assert len(groups) == 1
    gold = groups[0]
    assert gold.correlation_group == "GOLD"
    assert gold.total_risk == Decimal(700)
    assert set(gold.trade_ids) == {1, 2}


def test_correlated_exposure_ignores_trades_with_no_group_or_no_known_risk():
    trades = [(1, "GOLD", Decimal(400)), (2, None, Decimal(300)), (3, "GOLD", None)]
    groups = compute_correlated_exposure(trades)
    assert groups == []  # only one GOLD trade has both a group and a known risk
