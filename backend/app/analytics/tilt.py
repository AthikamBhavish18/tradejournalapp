"""Tilt detection — PRD §5.2: "automatically flag trades entered within N
minutes of a loss at above-average size, and trades taken after X
consecutive losses. Pure computed insight from existing data; cheap to
build, disproportionately useful."

Pure and DB-free, same discipline as the rest of app/analytics. "A loss"
means the immediately preceding trade specifically — a win in between
breaks the revenge pattern, even if an older loss is still recent in wall-
clock time. "Above-average size" is against the account's own overall
average `max_quantity`, not a rolling window; simplest defensible baseline,
and the one that doesn't shift under the trader as more data comes in.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class TradeForTilt:
    trade_id: int
    opened_at: dt.datetime
    closed_at: dt.datetime
    pnl_account: Decimal
    max_quantity: Decimal


@dataclass(frozen=True)
class TiltFlag:
    trade_id: int
    revenge_flag: bool
    consecutive_loss_flag: bool
    minutes_since_prior_loss: float | None
    consecutive_losses_before: int


def detect_tilt(
    trades: list[TradeForTilt],
    revenge_window_minutes: float = 15,
    consecutive_loss_threshold: int = 3,
) -> list[TiltFlag]:
    if not trades:
        return []

    ordered = sorted(trades, key=lambda t: t.opened_at)
    avg_size = sum((t.max_quantity for t in ordered), Decimal(0)) / len(ordered)

    flags: list[TiltFlag] = []
    prior: TradeForTilt | None = None
    consecutive_losses = 0

    for trade in ordered:
        revenge_flag = False
        minutes_since_prior_loss = None

        if prior is not None and prior.pnl_account < 0:
            minutes_since_prior_loss = (trade.opened_at - prior.closed_at).total_seconds() / 60
            if minutes_since_prior_loss <= revenge_window_minutes and trade.max_quantity > avg_size:
                revenge_flag = True

        flags.append(
            TiltFlag(
                trade_id=trade.trade_id,
                revenge_flag=revenge_flag,
                consecutive_loss_flag=consecutive_losses >= consecutive_loss_threshold,
                minutes_since_prior_loss=minutes_since_prior_loss,
                consecutive_losses_before=consecutive_losses,
            )
        )

        consecutive_losses = consecutive_losses + 1 if trade.pnl_account < 0 else 0
        prior = trade

    return flags
