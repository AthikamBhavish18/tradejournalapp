"""Prop account rule engine — PRD §3.

Pure and DB-free, same discipline as grouping.py/pnl.py: every rule takes
plain Decimal/date inputs already gathered from the DB by the caller
(app/api/v1/account_health.py) and returns a typed status, never touching
SQLAlchemy. "Model them as configurable data, never as hardcoded logic" — the
configurable data is the PropRuleset row; this module is the logic that
interprets it.

Known limitation (PRD §3): a post-hoc journal cannot reconstruct true
intraday equity from closed trades alone. Every status here is built from
daily (EOD) net P&L, so the trailing-drawdown figure is always labelled
`is_estimate=True` — never presented as authoritative. The manual override
fields on `account` let the user reconcile against what their broker's
dashboard actually shows.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

# ---------------------------------------------------------------------------
# Trailing maximum drawdown
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TrailingDrawdownStatus:
    high_water_mark: Decimal
    floor: Decimal
    current_equity: Decimal
    distance_to_floor: Decimal  # negative means the floor has been breached
    trailing_dd_amount: Decimal  # the configured allowance — for scaling distance_to_floor in the UI
    is_estimate: bool
    manual_override_remaining: Decimal | None
    manual_override_at: dt.datetime | None


def compute_trailing_drawdown(
    daily_net_pnl: list[tuple[dt.date, Decimal]],
    starting_balance: Decimal,
    trailing_dd_amount: Decimal | None,
    trailing_locks_at_breakeven: bool,
    manual_override_remaining: Decimal | None = None,
    manual_override_at: dt.datetime | None = None,
) -> TrailingDrawdownStatus | None:
    if trailing_dd_amount is None:
        return None

    equity = starting_balance
    high_water_mark = starting_balance
    for _, net_pnl in sorted(daily_net_pnl, key=lambda d: d[0]):
        equity += net_pnl
        high_water_mark = max(high_water_mark, equity)

    floor = high_water_mark - trailing_dd_amount
    if trailing_locks_at_breakeven and floor >= starting_balance:
        # the floor stops trailing once it first reaches breakeven — it
        # never descends, but per PRD §3 it also never rises past this point
        floor = starting_balance

    return TrailingDrawdownStatus(
        high_water_mark=high_water_mark,
        floor=floor,
        current_equity=equity,
        distance_to_floor=equity - floor,
        trailing_dd_amount=trailing_dd_amount,
        is_estimate=True,
        manual_override_remaining=manual_override_remaining,
        manual_override_at=manual_override_at,
    )


# ---------------------------------------------------------------------------
# Daily loss limit
# ---------------------------------------------------------------------------

DailyLossLevel = Literal["ok", "warn_50", "warn_75", "breached"]


@dataclass(frozen=True)
class DailyLossStatus:
    session_date: dt.date
    loss_today: Decimal  # positive = amount lost; 0 on a flat/profitable day
    limit: Decimal
    pct_consumed: Decimal
    level: DailyLossLevel


def compute_daily_loss_status(
    session_date: dt.date, today_net_pnl: Decimal, daily_loss_limit: Decimal | None
) -> DailyLossStatus | None:
    if daily_loss_limit is None or daily_loss_limit <= 0:
        return None
    loss_today = max(Decimal(0), -today_net_pnl)
    pct = loss_today / daily_loss_limit
    level: DailyLossLevel = "ok"
    if pct >= 1:
        level = "breached"
    elif pct >= Decimal("0.75"):
        level = "warn_75"
    elif pct >= Decimal("0.5"):
        level = "warn_50"
    return DailyLossStatus(session_date=session_date, loss_today=loss_today, limit=daily_loss_limit, pct_consumed=pct, level=level)


# ---------------------------------------------------------------------------
# Profit target
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ProfitTargetStatus:
    current_profit: Decimal
    target: Decimal
    pct_complete: Decimal


def compute_profit_target_status(total_net_pnl: Decimal, profit_target: Decimal | None) -> ProfitTargetStatus | None:
    if profit_target is None or profit_target <= 0:
        return None
    return ProfitTargetStatus(current_profit=total_net_pnl, target=profit_target, pct_complete=total_net_pnl / profit_target)


# ---------------------------------------------------------------------------
# Consistency rule
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ConsistencyStatus:
    total_profit: Decimal  # sum of *profitable* days only — see note below
    worst_day_date: dt.date | None
    worst_day_profit: Decimal
    worst_day_pct: Decimal | None  # worst_day_profit / total_profit, as a percentage (0-100 scale)
    limit_pct: Decimal
    is_compliant: bool
    additional_profit_needed: Decimal | None


def compute_consistency_status(
    daily_net_pnl: list[tuple[dt.date, Decimal]], consistency_pct: Decimal | None
) -> ConsistencyStatus | None:
    """PRD §3: "no single session may exceed X% of total profit." Measured
    against the sum of profitable days only, not net P&L — a losing day
    elsewhere shouldn't let a single blowout win "hide" behind it, which is
    how prop firms actually enforce this rule in practice.
    """
    if consistency_pct is None or consistency_pct <= 0:
        return None

    profitable_days = [(d, p) for d, p in daily_net_pnl if p > 0]
    total_profit = sum((p for _, p in profitable_days), Decimal(0))
    if not profitable_days or total_profit <= 0:
        return ConsistencyStatus(
            total_profit=total_profit, worst_day_date=None, worst_day_profit=Decimal(0), worst_day_pct=None,
            limit_pct=consistency_pct, is_compliant=True, additional_profit_needed=None,
        )

    worst_date, worst_profit = max(profitable_days, key=lambda item: item[1])
    worst_pct = (worst_profit / total_profit) * 100
    is_compliant = worst_pct <= consistency_pct

    additional_needed = None
    if not is_compliant:
        limit_fraction = consistency_pct / Decimal(100)
        # worst_profit / (total_profit + x) = limit_fraction, solved for x —
        # the additional profit needed *elsewhere* to dilute the worst day
        # back under the limit, without touching the worst day itself.
        additional_needed = (worst_profit / limit_fraction) - total_profit

    return ConsistencyStatus(
        total_profit=total_profit, worst_day_date=worst_date, worst_day_profit=worst_profit, worst_day_pct=worst_pct,
        limit_pct=consistency_pct, is_compliant=is_compliant, additional_profit_needed=additional_needed,
    )


# ---------------------------------------------------------------------------
# Contract limits
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ContractLimitViolation:
    trade_id: int
    root_symbol: str
    max_quantity: Decimal
    limit: Decimal


def find_contract_limit_violations(
    trades: list[tuple[int, str, Decimal]], max_contracts: int | None
) -> list[ContractLimitViolation]:
    if max_contracts is None:
        return []
    limit = Decimal(max_contracts)
    return [
        ContractLimitViolation(trade_id=trade_id, root_symbol=root_symbol, max_quantity=quantity, limit=limit)
        for trade_id, root_symbol, quantity in trades
        if quantity > limit
    ]


# ---------------------------------------------------------------------------
# [1.1] Concurrent correlated exposure
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CorrelatedExposureGroup:
    correlation_group: str
    total_risk: Decimal
    trade_ids: list[int]


def compute_correlated_exposure(
    open_trade_risks: list[tuple[int, str | None, Decimal | None]],
) -> list[CorrelatedExposureGroup]:
    """[1.1] PRD §3 — a trader can be within every per-instrument limit while
    carrying more combined risk than any single limit implies (a full GC
    position and a full MGC position at once). Only flags groups with two or
    more *currently open* trades sharing a correlation group and a known
    risk (stop recorded) — a lone open trade isn't "concurrent" by
    definition, and risk is unknowable without a stop.
    """
    by_group: dict[str, list[tuple[int, Decimal]]] = defaultdict(list)
    for trade_id, group, risk in open_trade_risks:
        if group is None or risk is None:
            continue
        by_group[group].append((trade_id, risk))

    groups = [
        CorrelatedExposureGroup(
            correlation_group=group, total_risk=sum((r for _, r in items), Decimal(0)), trade_ids=[tid for tid, _ in items]
        )
        for group, items in by_group.items()
        if len(items) >= 2
    ]
    return sorted(groups, key=lambda g: g.correlation_group)
