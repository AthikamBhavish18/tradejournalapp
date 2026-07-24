"""P&L and R-multiple engine — PRD §2.3, §2.5.

One formula covers both futures and forex; the only per-instrument inputs are
`point_value` and `tick_size` (PRD §2.3's seed table). Pure Decimal math, no
ORM — same rationale as services/grouping.py.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal


@dataclass(frozen=True)
class InstrumentEconomics:
    point_value: Decimal
    tick_size: Decimal


@dataclass(frozen=True)
class TradeEconomicsInput:
    direction: Literal[1, -1]
    avg_entry: Decimal
    quantity: Decimal  # trade.max_quantity — see compute_trade_economics docstring
    instrument: InstrumentEconomics
    avg_exit: Decimal | None = None
    fees: Decimal = Decimal(0)
    commissions: Decimal = Decimal(0)
    initial_stop: Decimal | None = None
    planned_entry: Decimal | None = None
    fx_rate_used: Decimal = Decimal(1)


@dataclass(frozen=True)
class TradeEconomics:
    gross_pnl: Decimal | None
    net_pnl: Decimal | None
    risk_per_unit: Decimal | None
    total_risk: Decimal | None
    r_multiple: Decimal | None
    pnl_native: Decimal | None
    fx_rate_used: Decimal
    pnl_account: Decimal | None
    entry_slippage_ticks: Decimal | None
    entry_slippage_r: Decimal | None


def compute_gross_pnl(entry_price: Decimal, exit_price: Decimal, direction: Literal[1, -1],
                       point_value: Decimal, quantity: Decimal) -> Decimal:
    return (exit_price - entry_price) * direction * point_value * quantity


def compute_net_pnl(gross_pnl: Decimal, fees: Decimal, commissions: Decimal) -> Decimal:
    return gross_pnl - fees - commissions


def compute_risk_per_unit(entry_price: Decimal, initial_stop: Decimal | None,
                           point_value: Decimal) -> Decimal | None:
    if initial_stop is None:
        return None
    return abs(entry_price - initial_stop) * point_value


def compute_r_multiple(net_pnl: Decimal | None, total_risk: Decimal | None) -> Decimal | None:
    """PRD §2.5 — null if no stop was recorded. Never estimated, never defaulted."""
    if net_pnl is None or total_risk is None:
        return None
    if total_risk == 0:
        # A recorded stop identical to entry price implies zero risk, which
        # makes R undefined rather than infinite — treat the same as "no stop".
        return None
    return net_pnl / total_risk


def compute_entry_slippage(avg_entry: Decimal, planned_entry: Decimal | None, direction: Literal[1, -1],
                            tick_size: Decimal, point_value: Decimal, quantity: Decimal,
                            total_risk: Decimal | None) -> tuple[Decimal | None, Decimal | None]:
    """[1.1] PRD §2.3 — execution-quality tracking.

    Sign convention: positive = adverse (the fill cost the trader ground
    relative to plan), negative = favourable, matching how "slippage" is
    normally talked about as a cost rather than the app's usual
    positive-is-good convention for P&L/R.
    """
    if planned_entry is None:
        return None, None
    slippage_price = (avg_entry - planned_entry) * direction
    slippage_ticks = slippage_price / tick_size
    if total_risk is None or total_risk == 0:
        return slippage_ticks, None
    slippage_r = (slippage_price * point_value * quantity) / total_risk
    return slippage_ticks, slippage_r


def compute_trade_economics(inp: TradeEconomicsInput) -> TradeEconomics:
    """Computes every derived economic field for one trade.

    `quantity` must be the trade's max_quantity: because avg_entry/avg_exit
    are already quantity-weighted across all opening/closing fills (PRD
    §2.2), and a closed trade's total opened quantity always equals its
    total closed quantity (flat to flat by construction), plugging in
    max_quantity here reproduces the same total P&L as summing every
    individual fill.
    """
    point_value = inp.instrument.point_value
    risk_per_unit = compute_risk_per_unit(inp.avg_entry, inp.initial_stop, point_value)
    total_risk = risk_per_unit * inp.quantity if risk_per_unit is not None else None

    gross_pnl = net_pnl = pnl_native = pnl_account = r_multiple = None
    if inp.avg_exit is not None:
        gross_pnl = compute_gross_pnl(inp.avg_entry, inp.avg_exit, inp.direction, point_value, inp.quantity)
        net_pnl = compute_net_pnl(gross_pnl, inp.fees, inp.commissions)
        pnl_native = net_pnl
        pnl_account = pnl_native * inp.fx_rate_used
        r_multiple = compute_r_multiple(net_pnl, total_risk)

    slippage_ticks, slippage_r = compute_entry_slippage(
        inp.avg_entry, inp.planned_entry, inp.direction, inp.instrument.tick_size,
        point_value, inp.quantity, total_risk,
    )

    return TradeEconomics(
        gross_pnl=gross_pnl,
        net_pnl=net_pnl,
        risk_per_unit=risk_per_unit,
        total_risk=total_risk,
        r_multiple=r_multiple,
        pnl_native=pnl_native,
        fx_rate_used=inp.fx_rate_used,
        pnl_account=pnl_account,
        entry_slippage_ticks=slippage_ticks,
        entry_slippage_r=slippage_r,
    )
