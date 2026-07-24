"""Materialised daily_stat rollup — PRD §2.7.

"Refreshed on trade close and import... computing them from raw trades on
every page load will not stay fast past a few thousand trades." Full
delete-and-rebuild per account rather than incremental updates: simplest
correct approach, and cheap enough at the single-user trade volumes this
app targets (PRD §7) — no need for the bookkeeping incremental refresh
would require (which historical day needs recomputing when a past trade's
stop gets edited, a void changes a day retroactively, etc).

high_water_mark here is a plain running high-water mark of cumulative
closed-trade net_pnl (EOD basis) — the equity-curve/drawdown-chart input
for the Phase 5 dashboard. dd_remaining is deliberately left null: turning
that into a real distance-to-trailing-floor figure needs the prop ruleset
engine's intraday/EOD basis handling and breakeven-lock logic (PRD §3),
which is Phase 6 scope. Populating it early with a naive number would be
exactly the "authoritative-looking but silently wrong" figure §3 warns
against.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.daily_stat import DailyStat
from app.models.enums import TradeStatus
from app.models.trade import Trade


def refresh_daily_stat(db: Session, account_id: int) -> None:
    trades = list(
        db.scalars(select(Trade).where(Trade.account_id == account_id, Trade.status == TradeStatus.CLOSED))
    )

    db.execute(delete(DailyStat).where(DailyStat.account_id == account_id))

    by_date: dict[dt.date, list[Trade]] = defaultdict(list)
    for t in trades:
        if t.session_date is not None:
            by_date[t.session_date].append(t)

    running_equity = Decimal(0)
    running_hwm = Decimal(0)
    for session_date in sorted(by_date):
        day_trades = by_date[session_date]
        net_pnl = sum((t.pnl_account for t in day_trades if t.pnl_account is not None), Decimal(0))
        r_values = [t.r_multiple for t in day_trades if t.r_multiple is not None]
        win_count = sum(1 for t in day_trades if t.pnl_account is not None and t.pnl_account > 0)
        gross_win = sum(
            (t.pnl_account for t in day_trades if t.pnl_account is not None and t.pnl_account > 0), Decimal(0)
        )
        gross_loss = sum(
            (t.pnl_account for t in day_trades if t.pnl_account is not None and t.pnl_account < 0), Decimal(0)
        )

        running_equity += net_pnl
        running_hwm = max(running_hwm, running_equity)

        db.add(
            DailyStat(
                account_id=account_id,
                session_date=session_date,
                net_pnl=net_pnl,
                net_r=sum(r_values, Decimal(0)) if r_values else None,
                trade_count=len(day_trades),
                win_count=win_count,
                gross_win=gross_win,
                gross_loss=gross_loss,
                high_water_mark=running_hwm,
                dd_remaining=None,
            )
        )
    db.flush()
