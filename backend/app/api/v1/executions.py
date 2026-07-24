import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.account import Account
from app.models.execution import Execution
from app.models.instrument import Instrument
from app.models.trade import Trade
from app.schemas.execution import ExecutionCreate, ExecutionRead, ManualEntryCreate
from app.schemas.trade import TradeRead
from app.services import daily_stat_sync, trade_sync

router = APIRouter(tags=["executions"])


def _require_account_and_instrument(db: Session, account_id: int, instrument_id: int) -> None:
    if db.get(Account, account_id) is None:
        raise HTTPException(422, "account_id does not exist")
    if db.get(Instrument, instrument_id) is None:
        raise HTTPException(422, "instrument_id does not exist")


@router.post("/executions", response_model=ExecutionRead, status_code=201)
def create_execution(payload: ExecutionCreate, db: Session = Depends(get_db)) -> Execution:
    """Raw execution CRUD (PRD §2.1) — inserts one immutable fill and
    triggers a regroup of every trade on that (account, contract)."""
    _require_account_and_instrument(db, payload.account_id, payload.instrument_id)
    execution = Execution(**payload.model_dump())
    db.add(execution)
    db.flush()
    trade_sync.sync_trades_for_contract(db, payload.account_id, payload.contract_symbol)
    daily_stat_sync.refresh_daily_stat(db, payload.account_id)
    db.commit()
    db.refresh(execution)
    return execution


@router.get("/executions", response_model=list[ExecutionRead])
def list_executions(
    account_id: int | None = None,
    contract_symbol: str | None = None,
    trade_id: int | None = None,
    db: Session = Depends(get_db),
) -> list[Execution]:
    """`contract_symbol` alone is not enough to scope to one trade — a
    contract flattens and reopens over time, so multiple flat-to-flat
    trades can share it (e.g. three separate NQZ26 trades on three
    different days). Pass `trade_id` to scope to exactly one trade's fills."""
    stmt = select(Execution)
    if account_id is not None:
        stmt = stmt.where(Execution.account_id == account_id)
    if contract_symbol is not None:
        stmt = stmt.where(Execution.contract_symbol == contract_symbol)
    if trade_id is not None:
        stmt = stmt.where(Execution.trade_id == trade_id)
    return list(db.scalars(stmt.order_by(Execution.executed_at)))


@router.get("/executions/{execution_id}", response_model=ExecutionRead)
def get_execution(execution_id: int, db: Session = Depends(get_db)) -> Execution:
    execution = db.get(Execution, execution_id)
    if execution is None:
        raise HTTPException(404, "execution not found")
    return execution


@router.post("/executions/manual-entry", response_model=TradeRead, status_code=201)
def create_manual_entry(payload: ManualEntryCreate, db: Session = Depends(get_db)) -> Trade:
    """PRD §5.1 — keyboard-first manual entry.

    Creates one opening execution and stashes the trader's plan (stop,
    target, and optionally a planned entry distinct from the actual fill —
    [1.1] §2.3 slippage tracking) onto the trade it lands on. Returns that
    trade with the plan applied and economics recomputed.
    """
    _require_account_and_instrument(db, payload.account_id, payload.instrument_id)

    execution = Execution(
        account_id=payload.account_id,
        instrument_id=payload.instrument_id,
        contract_symbol=payload.contract_symbol,
        side=payload.side,
        quantity=payload.quantity,
        price=payload.price,
        executed_at=payload.executed_at or dt.datetime.now(dt.timezone.utc),
    )
    db.add(execution)
    db.flush()

    trades = trade_sync.sync_trades_for_contract(db, payload.account_id, payload.contract_symbol)
    landed_trade = next(t for t in trades if execution.trade_id == t.id)

    # A follow-up manual entry (scaling in, or the closing leg) lands on the
    # same trade as the one that opened it. Only overwrite the plan fields
    # this specific call actually provided — a closing sell with no stop
    # field must not blank out the stop the opening buy already recorded.
    if payload.initial_stop is not None:
        landed_trade.initial_stop = payload.initial_stop
    if payload.planned_target is not None:
        landed_trade.planned_target = payload.planned_target
    if payload.planned_entry is not None:
        landed_trade.planned_entry = payload.planned_entry
    elif landed_trade.planned_entry is None:
        landed_trade.planned_entry = payload.price  # first entry on this trade: plan defaults to the fill
    trade_sync.recompute_trade_economics(db, landed_trade)
    daily_stat_sync.refresh_daily_stat(db, payload.account_id)

    db.commit()
    db.refresh(landed_trade)
    return landed_trade
