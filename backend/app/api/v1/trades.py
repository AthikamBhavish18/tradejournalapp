import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.enums import Session as SessionTag
from app.models.enums import TradeStatus
from app.models.playbook import Playbook, TradeRuleCheck
from app.models.trade import Trade
from app.schemas.trade import TradeRead, TradeUpdate, TradeVoid
from app.services import daily_stat_sync, trade_sync

router = APIRouter(tags=["trades"])


@router.get("/trades", response_model=list[TradeRead])
def list_trades(
    account_id: int | None = None,
    root_symbol: str | None = None,
    session: SessionTag | None = None,
    status: TradeStatus | None = None,
    session_date_from: dt.date | None = None,
    session_date_to: dt.date | None = None,
    db: Session = Depends(get_db),
) -> list[Trade]:
    stmt = select(Trade)
    if account_id is not None:
        stmt = stmt.where(Trade.account_id == account_id)
    if root_symbol is not None:
        stmt = stmt.where(Trade.root_symbol == root_symbol)
    if session is not None:
        stmt = stmt.where(Trade.session == session)
    if status is not None:
        stmt = stmt.where(Trade.status == status)
    else:
        stmt = stmt.where(Trade.status != TradeStatus.VOIDED)  # PRD §2.1: voided excluded by default
    if session_date_from is not None:
        stmt = stmt.where(Trade.session_date >= session_date_from)
    if session_date_to is not None:
        stmt = stmt.where(Trade.session_date <= session_date_to)
    return list(db.scalars(stmt.order_by(Trade.opened_at.desc())))


@router.get("/trades/{trade_id}", response_model=TradeRead)
def get_trade(trade_id: int, db: Session = Depends(get_db)) -> Trade:
    trade = db.get(Trade, trade_id)
    if trade is None:
        raise HTTPException(404, "trade not found")
    return trade


@router.patch("/trades/{trade_id}", response_model=TradeRead)
def update_trade(trade_id: int, payload: TradeUpdate, db: Session = Depends(get_db)) -> Trade:
    """Only the user-editable slice — everything computed is untouched here (PRD §2.1)."""
    trade = db.get(Trade, trade_id)
    if trade is None:
        raise HTTPException(404, "trade not found")

    updates = payload.model_dump(exclude_unset=True)
    if "playbook_id" in updates and updates["playbook_id"] != trade.playbook_id:
        new_playbook_id = updates["playbook_id"]
        if new_playbook_id is not None and db.get(Playbook, new_playbook_id) is None:
            raise HTTPException(422, "playbook_id does not exist")
        # rule checks belong to the old playbook's rule set — stale once
        # reassigned, so they don't silently misattribute adherence data
        db.execute(delete(TradeRuleCheck).where(TradeRuleCheck.trade_id == trade_id))

    for field, value in updates.items():
        setattr(trade, field, value)
    trade_sync.recompute_trade_economics(db, trade)
    daily_stat_sync.refresh_daily_stat(db, trade.account_id)
    db.commit()
    db.refresh(trade)
    return trade


@router.post("/trades/{trade_id}/void", response_model=TradeRead)
def void_trade(trade_id: int, payload: TradeVoid, db: Session = Depends(get_db)) -> Trade:
    """[1.1] PRD §2.1 — busted fills / fat-fingered entries, without deleting
    the underlying immutable executions. Excluded from every analytics query
    from this point on; retained in the trade log for audit."""
    trade = db.get(Trade, trade_id)
    if trade is None:
        raise HTTPException(404, "trade not found")
    trade.status = TradeStatus.VOIDED
    trade.void_reason = payload.void_reason
    db.flush()
    # voiding removes this trade's fills from the active pool, which can
    # change how the remaining fills on this contract group — resync them
    trade_sync.sync_trades_for_contract(db, trade.account_id, trade.contract_symbol)
    daily_stat_sync.refresh_daily_stat(db, trade.account_id)
    db.commit()
    db.refresh(trade)
    return trade
