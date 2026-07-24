from decimal import Decimal

from pydantic import BaseModel


class AccountStats(BaseModel):
    """PRD §5.1 dashboard tiles — basic aggregate stats, computed on demand
    from closed trades. (The materialised daily_stat rollup that the
    calendar heatmap/prop tracker read from is a Phase 5/6 concern; this is
    the plain aggregate query version.)"""

    account_id: int
    trade_count: int
    win_count: int
    win_rate: Decimal | None
    net_pnl: Decimal
    net_r: Decimal | None
    gross_win: Decimal
    gross_loss: Decimal
    expectancy_r: Decimal | None
    profit_factor: Decimal | None
    trades_missing_stop: int
