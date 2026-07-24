import datetime as dt
from decimal import Decimal

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.services.grouping import ExecutionInput, Side, group_executions

UTC = dt.timezone.utc


def ex(id_, side, qty, price, minute, account="A1", symbol="NQH26", root="NQ", instrument="NQ", ext_id=None):
    return ExecutionInput(
        id=id_,
        account_id=account,
        instrument_id=instrument,
        root_symbol=root,
        contract_symbol=symbol,
        side=side,
        quantity=Decimal(qty),
        price=Decimal(price),
        executed_at=dt.datetime(2026, 1, 5, 0, 0, tzinfo=UTC) + dt.timedelta(minutes=minute),
        external_id=ext_id,
    )


# ---------------------------------------------------------------------------
# Example-based edge cases (PRD §2.2, §7 "must have thorough unit tests")
# ---------------------------------------------------------------------------


def test_simple_long_trade():
    execs = [ex(1, Side.BUY, 1, "100.00", 0), ex(2, Side.SELL, 1, "101.00", 1)]
    [trade] = group_executions(execs)
    assert trade.status == "closed"
    assert trade.direction == 1
    assert trade.avg_entry == Decimal("100.00")
    assert trade.avg_exit == Decimal("101.00")
    assert trade.max_quantity == Decimal(1)


def test_simple_short_trade():
    execs = [ex(1, Side.SELL, 1, "100.00", 0), ex(2, Side.BUY, 1, "99.00", 1)]
    [trade] = group_executions(execs)
    assert trade.direction == -1
    assert trade.avg_entry == Decimal("100.00")
    assert trade.avg_exit == Decimal("99.00")


def test_scale_in_quantity_weighted_avg_entry():
    execs = [
        ex(1, Side.BUY, 1, "100.00", 0),
        ex(2, Side.BUY, 1, "102.00", 1),
        ex(3, Side.SELL, 2, "101.00", 2),
    ]
    [trade] = group_executions(execs)
    assert trade.avg_entry == Decimal("101.00")  # (100+102)/2
    assert trade.max_quantity == Decimal(2)


def test_scaled_exit_produces_multiple_close_legs():
    """[1.1] PRD §2.2 exit-legs — a partial-out sequence must be individually recoverable."""
    execs = [
        ex(1, Side.BUY, 3, "100.00", 0),
        ex(2, Side.SELL, 1, "103.00", 1),  # first leg: +3R-ish partial
        ex(3, Side.SELL, 2, "101.00", 2),  # second leg
    ]
    [trade] = group_executions(execs)
    assert trade.avg_exit == (Decimal("103.00") * 1 + Decimal("101.00") * 2) / 3
    assert len(trade.exit_legs) == 2
    assert trade.exit_legs[0].quantity == Decimal(1)
    assert trade.exit_legs[0].price == Decimal("103.00")
    assert trade.exit_legs[1].quantity == Decimal(2)


def test_flip_in_one_fill_splits_into_close_and_open():
    """PRD §2.2: short 2 -> buy 5 -> long 3 splits into a closing 2 and an opening 3."""
    execs = [
        ex(1, Side.SELL, 2, "100.00", 0),
        ex(2, Side.BUY, 5, "101.00", 1),
    ]
    trades = group_executions(execs)
    assert len(trades) == 2

    short_trade, long_trade = trades
    assert short_trade.direction == -1
    assert short_trade.status == "closed"
    assert short_trade.avg_entry == Decimal("100.00")
    assert short_trade.avg_exit == Decimal("101.00")
    assert short_trade.max_quantity == Decimal(2)

    assert long_trade.direction == 1
    assert long_trade.status == "open"
    assert long_trade.avg_entry == Decimal("101.00")
    assert long_trade.avg_exit is None
    assert long_trade.max_quantity == Decimal(3)

    # the flip execution (id=2) must appear on both trades, split 2 + 3 = 5
    assert short_trade.execution_ids == [1, 2]
    assert long_trade.execution_ids == [2]
    close_fill = short_trade.fills[-1]
    open_fill = long_trade.fills[0]
    assert close_fill.execution_id == 2 and close_fill.quantity == Decimal(2)
    assert open_fill.execution_id == 2 and open_fill.quantity == Decimal(3)


def test_still_open_at_import_time():
    execs = [ex(1, Side.BUY, 2, "100.00", 0)]
    [trade] = group_executions(execs)
    assert trade.status == "open"
    assert trade.closed_at is None
    assert trade.avg_exit is None
    assert trade.hold_seconds is None


def test_contract_rollover_treated_as_separate_trades():
    """PRD §2.2: rollover mid-position -> two separate trades, since grouping keys on contract_symbol."""
    execs = [
        ex(1, Side.BUY, 1, "100.00", 0, symbol="NQH26"),
        ex(2, Side.SELL, 1, "105.00", 1, symbol="NQH26"),
        ex(3, Side.BUY, 1, "106.00", 2, symbol="NQM26"),
        ex(4, Side.SELL, 1, "108.00", 3, symbol="NQM26"),
    ]
    trades = group_executions(execs)
    assert len(trades) == 2
    assert {t.contract_symbol for t in trades} == {"NQH26", "NQM26"}


def test_out_of_order_timestamps_sorted_before_grouping():
    """PRD §2.2: sort by (executed_at, external_id) before grouping."""
    early = ex(1, Side.BUY, 1, "100.00", 5)  # inserted "late" but executed earlier
    late = ex(2, Side.SELL, 1, "110.00", 10)
    execs_out_of_order = [late, early]
    [trade] = group_executions(execs_out_of_order)
    assert trade.avg_entry == Decimal("100.00")
    assert trade.avg_exit == Decimal("110.00")


def test_partitions_by_account_and_contract_independently():
    execs = [
        ex(1, Side.BUY, 1, "100.00", 0, account="A1", symbol="NQH26"),
        ex(2, Side.SELL, 1, "101.00", 1, account="A1", symbol="NQH26"),
        ex(3, Side.BUY, 1, "2000.00", 0, account="A1", symbol="GCJ26", root="GC", instrument="GC"),
        ex(4, Side.SELL, 1, "2010.00", 1, account="A1", symbol="GCJ26", root="GC", instrument="GC"),
        ex(5, Side.BUY, 1, "100.00", 0, account="A2", symbol="NQH26"),
    ]
    trades = group_executions(execs)
    assert len(trades) == 3
    open_trades = [t for t in trades if t.status == "open"]
    assert len(open_trades) == 1
    assert open_trades[0].account_id == "A2"


def test_recomputation_is_idempotent():
    execs = [
        ex(1, Side.BUY, 2, "100.00", 0),
        ex(2, Side.SELL, 1, "101.00", 1),
        ex(3, Side.SELL, 1, "99.00", 2),
    ]
    first = group_executions(execs)
    second = group_executions(list(execs))
    assert first == second


def test_rejects_naive_datetime():
    with pytest.raises(ValueError):
        ExecutionInput(
            id=1, account_id="A1", instrument_id="NQ", root_symbol="NQ", contract_symbol="NQH26",
            side=Side.BUY, quantity=Decimal(1), price=Decimal(100),
            executed_at=dt.datetime(2026, 1, 5),  # naive
        )


@pytest.mark.parametrize("quantity,price", [(Decimal(0), Decimal(100)), (Decimal(-1), Decimal(100)),
                                             (Decimal(1), Decimal(0)), (Decimal(1), Decimal(-5))])
def test_rejects_non_positive_quantity_or_price(quantity, price):
    with pytest.raises(ValueError):
        ExecutionInput(
            id=1, account_id="A1", instrument_id="NQ", root_symbol="NQ", contract_symbol="NQH26",
            side=Side.BUY, quantity=quantity, price=price,
            executed_at=dt.datetime(2026, 1, 5, tzinfo=UTC),
        )


def test_hold_seconds_computed_for_closed_trade():
    execs = [ex(1, Side.BUY, 1, "100.00", 0), ex(2, Side.SELL, 1, "101.00", 90)]
    [trade] = group_executions(execs)
    assert trade.hold_seconds == 90 * 60


# ---------------------------------------------------------------------------
# Property-based tests (PRD §7 [1.1] — the grouper's real risk is the edge
# case nobody thought to write an example for).
# ---------------------------------------------------------------------------

_fill_strategy = st.tuples(
    st.sampled_from([Side.BUY, Side.SELL]),
    st.integers(min_value=1, max_value=5),
    st.integers(min_value=90, max_value=110),
)


def _build_executions(fills, account="A1", symbol="NQH26"):
    return [
        ex(i, side, qty, str(price), minute=i, account=account, symbol=symbol)
        for i, (side, qty, price) in enumerate(fills)
    ]


@given(fills=st.lists(_fill_strategy, min_size=1, max_size=15))
@settings(max_examples=200)
def test_property_execution_quantity_is_conserved_across_splits(fills):
    """Every execution's quantity must be fully accounted for across the fills
    it contributes to (1 fill normally, 2 on a flip) — never created or lost."""
    execs = _build_executions(fills)
    trades = group_executions(execs)

    by_execution: dict[int, Decimal] = {}
    for trade in trades:
        for f in trade.fills:
            by_execution[f.execution_id] = by_execution.get(f.execution_id, Decimal(0)) + f.quantity

    for e in execs:
        assert by_execution.get(e.id, Decimal(0)) == e.quantity


@given(fills=st.lists(_fill_strategy, min_size=1, max_size=15))
@settings(max_examples=200)
def test_property_net_signed_position_is_conserved(fills):
    """Replaying every trade's fills must reproduce the same net signed
    position as replaying the raw executions directly — grouping cannot
    silently gain or lose position."""
    execs = _build_executions(fills)
    trades = group_executions(execs)

    expected_net = sum((e.signed_qty for e in execs), Decimal(0))

    actual_net = Decimal(0)
    for trade in trades:
        opened = sum((f.quantity for f in trade.fills if f.role == "open"), Decimal(0))
        closed = sum((f.quantity for f in trade.fills if f.role == "close"), Decimal(0))
        actual_net += trade.direction * (opened - closed)

    assert actual_net == expected_net


@given(fills=st.lists(_fill_strategy, min_size=1, max_size=15))
@settings(max_examples=200)
def test_property_grouping_is_order_independent(fills):
    """PRD §2.1/§2.2 idempotency: shuffling the input list (timestamps stay
    fixed on each execution) must not change the result, since the grouper
    re-sorts internally by (executed_at, external_id)."""
    execs = _build_executions(fills)
    shuffled = list(reversed(execs))

    assert group_executions(execs) == group_executions(shuffled)


@given(fills=st.lists(_fill_strategy, min_size=1, max_size=15))
@settings(max_examples=200)
def test_property_at_most_one_open_trade_per_partition(fills):
    execs = _build_executions(fills)
    trades = group_executions(execs)
    open_trades = [t for t in trades if t.status == "open"]
    assert len(open_trades) <= 1
    if open_trades:
        # the open trade must be the last one chronologically
        assert open_trades[0] is trades[-1]
