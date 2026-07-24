import datetime as dt
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.account import Account
from app.models.daily_stat import DailyStat
from app.models.enums import TradeStatus
from app.models.instrument import Instrument
from app.models.trade import Trade
from app.schemas.account_health import AccountHealthResponse
from app.services import prop_rules
from app.services.pnl import compute_risk_per_unit
from app.services.session import determine_session_date

router = APIRouter(tags=["account-health"])

# Account-level "today" for the daily-loss check uses the CME futures roll
# (18:00 ET) as the default trading-day boundary — the same convention used
# for session_date throughout the app (PRD §2.6) — since an account isn't
# tied to one instrument's own day_roll_time.
_DEFAULT_ROLL = dt.time(18, 0)


@router.get("/accounts/{account_id}/health", response_model=AccountHealthResponse)
def get_account_health(account_id: int, db: Session = Depends(get_db)) -> AccountHealthResponse:
    """PRD §3 — prop account rule engine. Every figure here is computed from
    configurable PropRuleset data, never hardcoded logic; an account with no
    ruleset attached gets an honestly-empty response, not zeros dressed up
    as real numbers."""
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(404, "account not found")

    ruleset = account.prop_ruleset
    if ruleset is None:
        return AccountHealthResponse(
            has_prop_ruleset=False, trailing_drawdown=None, daily_loss=None, profit_target=None,
            consistency=None, contract_violations=[], correlated_exposure=[],
        )

    daily_stats = list(db.scalars(select(DailyStat).where(DailyStat.account_id == account_id)))
    daily_net_pnl = [(s.session_date, s.net_pnl) for s in daily_stats]

    trailing_drawdown = prop_rules.compute_trailing_drawdown(
        daily_net_pnl, account.starting_balance, ruleset.trailing_dd_amount, ruleset.trailing_locks_at_breakeven,
        account.manual_drawdown_remaining, account.manual_drawdown_updated_at,
    )

    today = determine_session_date(dt.datetime.now(dt.timezone.utc), _DEFAULT_ROLL)
    today_net_pnl = next((s.net_pnl for s in daily_stats if s.session_date == today), Decimal(0))
    daily_loss = prop_rules.compute_daily_loss_status(today, today_net_pnl, ruleset.daily_loss_limit)

    total_net_pnl = sum((s.net_pnl for s in daily_stats), Decimal(0))
    profit_target = prop_rules.compute_profit_target_status(total_net_pnl, ruleset.profit_target)

    consistency = prop_rules.compute_consistency_status(daily_net_pnl, ruleset.consistency_pct)

    all_trades = list(
        db.scalars(select(Trade).where(Trade.account_id == account_id, Trade.status != TradeStatus.VOIDED))
    )
    contract_violations = prop_rules.find_contract_limit_violations(
        [(t.id, t.root_symbol, t.max_quantity) for t in all_trades], ruleset.max_contracts
    )

    open_trades = [t for t in all_trades if t.status == TradeStatus.OPEN]
    instruments_by_id = {i.id: i for i in db.scalars(select(Instrument))}
    open_trade_risks = []
    for t in open_trades:
        instrument = instruments_by_id.get(t.instrument_id)
        correlation_group = instrument.correlation_group if instrument else None
        risk_per_unit = (
            compute_risk_per_unit(t.avg_entry, t.initial_stop, instrument.point_value) if instrument else None
        )
        total_risk = risk_per_unit * t.max_quantity if risk_per_unit is not None else None
        open_trade_risks.append((t.id, correlation_group, total_risk))
    correlated_exposure = prop_rules.compute_correlated_exposure(open_trade_risks)

    return AccountHealthResponse(
        has_prop_ruleset=True,
        trailing_drawdown=trailing_drawdown,
        daily_loss=daily_loss,
        profit_target=profit_target,
        consistency=consistency,
        contract_violations=contract_violations,
        correlated_exposure=correlated_exposure,
    )
