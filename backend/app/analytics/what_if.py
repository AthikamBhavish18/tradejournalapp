"""What-if simulator — PRD §5.2: "let the trader exclude a session or all
rule-breaking trades and see the resulting equity curve next to the real
one." Answers "how much of my edge (or drawdown) came from this pattern?"

Pure and DB-free, same discipline as the rest of app/analytics. `broke_rule`
is per-trade and ternary: True (at least one checked rule broken), False
(all checked rules followed), or None (no rule check ever recorded) — a
trade nobody reviewed is never treated as rule-breaking, mirroring
rule_adherence's "unreviewed isn't silently compliant" stance turned around:
here it means unreviewed is never silently excluded either.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class TradeForWhatIf:
    trade_id: int
    closed_at: dt.datetime
    pnl_account: Decimal
    r_multiple: Decimal | None
    session: str | None
    broke_rule: bool | None


@dataclass(frozen=True)
class WhatIfPoint:
    trade_id: int
    closed_at: dt.datetime
    cumulative_pnl: float
    cumulative_r: float


@dataclass(frozen=True)
class WhatIfResult:
    actual: list[WhatIfPoint]
    simulated: list[WhatIfPoint]
    excluded_trade_count: int


def _cumulative_curve(trades: list[TradeForWhatIf]) -> list[WhatIfPoint]:
    ordered = sorted(trades, key=lambda t: t.closed_at)
    points: list[WhatIfPoint] = []
    cum_pnl = Decimal(0)
    cum_r = Decimal(0)
    for t in ordered:
        cum_pnl += t.pnl_account
        cum_r += t.r_multiple if t.r_multiple is not None else Decimal(0)
        points.append(
            WhatIfPoint(trade_id=t.trade_id, closed_at=t.closed_at, cumulative_pnl=float(cum_pnl), cumulative_r=float(cum_r))
        )
    return points


def simulate_what_if(
    trades: list[TradeForWhatIf],
    exclude_sessions: set[str] | None = None,
    exclude_rule_breaking: bool = False,
) -> WhatIfResult:
    exclude_sessions = exclude_sessions or set()
    actual = _cumulative_curve(trades)

    def is_excluded(t: TradeForWhatIf) -> bool:
        if t.session is not None and t.session in exclude_sessions:
            return True
        if exclude_rule_breaking and t.broke_rule is True:
            return True
        return False

    kept = [t for t in trades if not is_excluded(t)]
    simulated = _cumulative_curve(kept)
    return WhatIfResult(actual=actual, simulated=simulated, excluded_trade_count=len(trades) - len(kept))
