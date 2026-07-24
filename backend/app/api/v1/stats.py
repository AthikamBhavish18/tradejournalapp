from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.account import Account
from app.models.enums import TradeStatus
from app.models.trade import Trade
from app.schemas.stats import AccountStats

router = APIRouter(tags=["stats"])


@router.get("/accounts/{account_id}/stats", response_model=AccountStats)
def get_account_stats(account_id: int, db: Session = Depends(get_db)) -> AccountStats:
    """PRD §5.1 dashboard tiles, computed directly from closed trades.

    A materialised daily_stat rollup (PRD §2.7) is a Phase 5/6 concern for
    when the calendar heatmap/prop tracker need this to stay fast past a few
    thousand trades; this is the plain-query version for Phase 2.
    """
    if db.get(Account, account_id) is None:
        raise HTTPException(404, "account not found")

    closed = list(
        db.scalars(
            select(Trade).where(
                Trade.account_id == account_id,
                Trade.status == TradeStatus.CLOSED,
            )
        )
    )

    trade_count = len(closed)
    win_count = sum(1 for t in closed if t.pnl_account is not None and t.pnl_account > 0)
    net_pnl = sum((t.pnl_account for t in closed if t.pnl_account is not None), Decimal(0))
    gross_win = sum(
        (t.pnl_account for t in closed if t.pnl_account is not None and t.pnl_account > 0), Decimal(0)
    )
    gross_loss = sum(
        (t.pnl_account for t in closed if t.pnl_account is not None and t.pnl_account < 0), Decimal(0)
    )

    r_values = [t.r_multiple for t in closed if t.r_multiple is not None]
    net_r = sum(r_values, Decimal(0)) if r_values else None
    expectancy_r = (net_r / len(r_values)) if r_values else None
    trades_missing_stop = trade_count - len(r_values)  # PRD §2.5 — the nag that trains the habit

    win_rate = (Decimal(win_count) / trade_count) if trade_count else None
    profit_factor = (gross_win / abs(gross_loss)) if gross_loss != 0 else None

    return AccountStats(
        account_id=account_id,
        trade_count=trade_count,
        win_count=win_count,
        win_rate=win_rate,
        net_pnl=net_pnl,
        net_r=net_r,
        gross_win=gross_win,
        gross_loss=gross_loss,
        expectancy_r=expectancy_r,
        profit_factor=profit_factor,
        trades_missing_stop=trades_missing_stop,
    )
