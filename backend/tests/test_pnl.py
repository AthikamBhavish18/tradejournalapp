from decimal import Decimal

import pytest

from app.services.pnl import (
    InstrumentEconomics,
    TradeEconomicsInput,
    compute_entry_slippage,
    compute_gross_pnl,
    compute_net_pnl,
    compute_r_multiple,
    compute_risk_per_unit,
    compute_trade_economics,
)

# PRD §2.3 seed table — (root_symbol, point_value, tick_size, currency)
SEED_INSTRUMENTS = [
    ("GC", Decimal(100), Decimal("0.10"), "USD"),
    ("MGC", Decimal(10), Decimal("0.10"), "USD"),
    ("NQ", Decimal(20), Decimal("0.25"), "USD"),
    ("MNQ", Decimal(2), Decimal("0.25"), "USD"),
    ("EURUSD", Decimal(100_000), Decimal("0.00001"), "USD"),
    ("GBPUSD", Decimal(100_000), Decimal("0.00001"), "USD"),
    ("USDJPY", Decimal(100_000), Decimal("0.001"), "JPY"),
    ("XAUUSD", Decimal(100), Decimal("0.01"), "USD"),
]


# ---------------------------------------------------------------------------
# PRD §7 "one test per instrument in the seed table, both directions, with fees"
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("root_symbol,point_value,tick_size,currency", SEED_INSTRUMENTS)
@pytest.mark.parametrize("direction", [1, -1])
def test_pnl_matches_unified_formula_for_every_seed_instrument(root_symbol, point_value, tick_size, currency, direction):
    entry_price = Decimal("100.00")
    # profitable move in the trade's own direction: up for long, down for short
    exit_price = entry_price + (Decimal("5.00") * direction)
    quantity = Decimal(2)
    fees = Decimal("2.50")
    commissions = Decimal("4.20")

    expected_gross = (exit_price - entry_price) * direction * point_value * quantity
    expected_net = expected_gross - fees - commissions
    assert compute_gross_pnl(entry_price, exit_price, direction, point_value, quantity) == expected_gross
    assert compute_net_pnl(expected_gross, fees, commissions) == expected_net

    inp = TradeEconomicsInput(
        direction=direction,
        avg_entry=entry_price,
        avg_exit=exit_price,
        quantity=quantity,
        instrument=InstrumentEconomics(point_value=point_value, tick_size=tick_size),
        fees=fees,
        commissions=commissions,
    )
    result = compute_trade_economics(inp)
    assert result.gross_pnl == expected_gross
    assert result.net_pnl == expected_net
    # USD-quoted-on-USD-account and JPY-quoted-on-USD-account must be the
    # same code path (PRD §2.3): fx_rate_used defaults to 1, pnl_account == pnl_native.
    assert result.pnl_native == expected_net
    assert result.pnl_account == expected_net
    assert result.fx_rate_used == Decimal(1)


@pytest.mark.parametrize("root_symbol,point_value,tick_size,currency", SEED_INSTRUMENTS)
@pytest.mark.parametrize("direction", [1, -1])
def test_r_multiple_for_every_seed_instrument(root_symbol, point_value, tick_size, currency, direction):
    entry_price = Decimal("100.00")
    exit_price = entry_price + (Decimal("5.00") * direction)
    stop = entry_price - (Decimal("2.00") * direction)  # stop is always against the position
    quantity = Decimal(2)

    risk_per_unit = compute_risk_per_unit(entry_price, stop, point_value)
    assert risk_per_unit == Decimal("2.00") * point_value
    total_risk = risk_per_unit * quantity

    gross = compute_gross_pnl(entry_price, exit_price, direction, point_value, quantity)
    net = compute_net_pnl(gross, Decimal(0), Decimal(0))
    r = compute_r_multiple(net, total_risk)
    # 5-point favourable move against a 2-point stop is a clean 2.5R, for every instrument.
    assert r == Decimal("2.5")

    inp = TradeEconomicsInput(
        direction=direction, avg_entry=entry_price, avg_exit=exit_price, quantity=quantity,
        instrument=InstrumentEconomics(point_value=point_value, tick_size=tick_size),
        initial_stop=stop,
    )
    result = compute_trade_economics(inp)
    assert result.r_multiple == Decimal("2.5")
    assert result.total_risk == total_risk


# ---------------------------------------------------------------------------
# PRD §2.5 — r_multiple must be null, never estimated, when no stop was recorded
# ---------------------------------------------------------------------------


def test_r_multiple_is_null_without_initial_stop():
    assert compute_r_multiple(Decimal(500), None) is None

    inp = TradeEconomicsInput(
        direction=1, avg_entry=Decimal(100), avg_exit=Decimal(105), quantity=Decimal(1),
        instrument=InstrumentEconomics(point_value=Decimal(20), tick_size=Decimal("0.25")),
        initial_stop=None,
    )
    result = compute_trade_economics(inp)
    assert result.r_multiple is None
    assert result.total_risk is None
    # gross/net P&L are independent of whether a stop was recorded
    assert result.net_pnl is not None


def test_r_multiple_is_null_when_stop_equals_entry():
    """A zero-width stop makes risk (and therefore R) undefined, not infinite."""
    assert compute_r_multiple(Decimal(500), Decimal(0)) is None


def test_open_trade_has_no_pnl_yet():
    inp = TradeEconomicsInput(
        direction=1, avg_entry=Decimal(100), avg_exit=None, quantity=Decimal(1),
        instrument=InstrumentEconomics(point_value=Decimal(20), tick_size=Decimal("0.25")),
        initial_stop=Decimal(98),
    )
    result = compute_trade_economics(inp)
    assert result.gross_pnl is None
    assert result.net_pnl is None
    assert result.r_multiple is None
    # risk is knowable at entry, independent of whether the trade has closed
    assert result.total_risk == Decimal(2) * Decimal(20)


# ---------------------------------------------------------------------------
# Currency conversion (PRD §2.3) — JPY-denominated instrument on a USD account
# ---------------------------------------------------------------------------


def test_currency_conversion_for_jpy_denominated_instrument():
    inp = TradeEconomicsInput(
        direction=1, avg_entry=Decimal("150.000"), avg_exit=Decimal("151.000"), quantity=Decimal("0.1"),
        instrument=InstrumentEconomics(point_value=Decimal(100_000), tick_size=Decimal("0.001")),
        fx_rate_used=Decimal("0.0067"),  # illustrative USD-per-JPY rate
    )
    result = compute_trade_economics(inp)
    expected_native = (Decimal("151.000") - Decimal("150.000")) * 1 * Decimal(100_000) * Decimal("0.1")
    assert result.pnl_native == expected_native
    assert result.pnl_account == expected_native * Decimal("0.0067")


# ---------------------------------------------------------------------------
# [1.1] PRD §2.3 — entry slippage / execution quality
# ---------------------------------------------------------------------------


def test_entry_slippage_is_null_without_planned_entry():
    ticks, r = compute_entry_slippage(
        Decimal(100), None, 1, Decimal("0.25"), Decimal(20), Decimal(1), total_risk=Decimal(40)
    )
    assert ticks is None
    assert r is None


def test_entry_slippage_adverse_on_long_when_filled_worse():
    # Long, planned to buy at 100, actually paid 100.50 -> adverse (positive)
    ticks, r = compute_entry_slippage(
        avg_entry=Decimal("100.50"), planned_entry=Decimal("100.00"), direction=1,
        tick_size=Decimal("0.25"), point_value=Decimal(20), quantity=Decimal(1), total_risk=Decimal(40),
    )
    assert ticks == Decimal("2")  # 0.50 / 0.25
    assert r == (Decimal("0.50") * Decimal(20) * Decimal(1)) / Decimal(40)


def test_entry_slippage_adverse_on_short_when_filled_worse():
    # Short, planned to sell at 100, actually sold at 99.50 (worse fill for a short) -> adverse (positive)
    ticks, r = compute_entry_slippage(
        avg_entry=Decimal("99.50"), planned_entry=Decimal("100.00"), direction=-1,
        tick_size=Decimal("0.25"), point_value=Decimal(20), quantity=Decimal(1), total_risk=Decimal(40),
    )
    assert ticks == Decimal("2")
    assert r > 0


def test_entry_slippage_favourable_when_filled_better():
    # Long, planned 100, filled at 99.75 (paid less) -> favourable (negative)
    ticks, r = compute_entry_slippage(
        avg_entry=Decimal("99.75"), planned_entry=Decimal("100.00"), direction=1,
        tick_size=Decimal("0.25"), point_value=Decimal(20), quantity=Decimal(1), total_risk=Decimal(40),
    )
    assert ticks == Decimal("-1")
    assert r < 0


def test_entry_slippage_r_null_without_stop_even_with_planned_entry():
    ticks, r = compute_entry_slippage(
        avg_entry=Decimal("100.50"), planned_entry=Decimal("100.00"), direction=1,
        tick_size=Decimal("0.25"), point_value=Decimal(20), quantity=Decimal(1), total_risk=None,
    )
    assert ticks == Decimal("2")
    assert r is None
