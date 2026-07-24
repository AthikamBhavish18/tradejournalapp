from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.db import get_db
from app.models.playbook import Playbook, PlaybookRule, TradeRuleCheck
from app.models.trade import Trade
from app.schemas.playbook import (
    PlaybookCreate,
    PlaybookRead,
    PlaybookRuleCreate,
    PlaybookRuleRead,
    PlaybookRuleUpdate,
    PlaybookUpdate,
    TradeRuleCheckIn,
    TradeRuleCheckRead,
)

router = APIRouter(tags=["playbooks"])


@router.post("/playbooks", response_model=PlaybookRead, status_code=201)
def create_playbook(payload: PlaybookCreate, db: Session = Depends(get_db)) -> Playbook:
    playbook = Playbook(name=payload.name, description=payload.description, market=payload.market, is_active=payload.is_active)
    playbook.rules = [PlaybookRule(text=r.text, sort_order=r.sort_order) for r in payload.rules]
    db.add(playbook)
    db.commit()
    db.refresh(playbook)
    return playbook


@router.get("/playbooks", response_model=list[PlaybookRead])
def list_playbooks(is_active: bool | None = None, db: Session = Depends(get_db)) -> list[Playbook]:
    stmt = select(Playbook).options(selectinload(Playbook.rules))
    if is_active is not None:
        stmt = stmt.where(Playbook.is_active == is_active)
    return list(db.scalars(stmt))


@router.get("/playbooks/{playbook_id}", response_model=PlaybookRead)
def get_playbook(playbook_id: int, db: Session = Depends(get_db)) -> Playbook:
    playbook = db.get(Playbook, playbook_id, options=[selectinload(Playbook.rules)])
    if playbook is None:
        raise HTTPException(404, "playbook not found")
    return playbook


@router.patch("/playbooks/{playbook_id}", response_model=PlaybookRead)
def update_playbook(playbook_id: int, payload: PlaybookUpdate, db: Session = Depends(get_db)) -> Playbook:
    playbook = db.get(Playbook, playbook_id, options=[selectinload(Playbook.rules)])
    if playbook is None:
        raise HTTPException(404, "playbook not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(playbook, field, value)
    db.commit()
    db.refresh(playbook)
    return playbook


@router.delete("/playbooks/{playbook_id}", status_code=204)
def delete_playbook(playbook_id: int, db: Session = Depends(get_db)) -> None:
    """Blocked (422) while any trade still references this playbook — retire
    it via `is_active=false` instead of deleting history out from under a
    trade's rule-adherence record."""
    playbook = db.get(Playbook, playbook_id)
    if playbook is None:
        raise HTTPException(404, "playbook not found")
    in_use = db.scalar(select(Trade.id).where(Trade.playbook_id == playbook_id).limit(1))
    if in_use is not None:
        raise HTTPException(422, "playbook is assigned to trades — set is_active=false instead of deleting")
    db.delete(playbook)
    db.commit()


@router.post("/playbooks/{playbook_id}/rules", response_model=PlaybookRuleRead, status_code=201)
def create_playbook_rule(playbook_id: int, payload: PlaybookRuleCreate, db: Session = Depends(get_db)) -> PlaybookRule:
    if db.get(Playbook, playbook_id) is None:
        raise HTTPException(404, "playbook not found")
    rule = PlaybookRule(playbook_id=playbook_id, text=payload.text, sort_order=payload.sort_order)
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.patch("/playbook-rules/{rule_id}", response_model=PlaybookRuleRead)
def update_playbook_rule(rule_id: int, payload: PlaybookRuleUpdate, db: Session = Depends(get_db)) -> PlaybookRule:
    rule = db.get(PlaybookRule, rule_id)
    if rule is None:
        raise HTTPException(404, "playbook rule not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(rule, field, value)
    db.commit()
    db.refresh(rule)
    return rule


@router.delete("/playbook-rules/{rule_id}", status_code=204)
def delete_playbook_rule(rule_id: int, db: Session = Depends(get_db)) -> None:
    """Deleting a rule also deletes any trade_rule_check rows against it
    (cascade) — those individual ticks stop existing, but the trades and
    their playbook assignment are untouched. Prefer is_active=false to keep
    historical adherence data intact; this is for correcting a mistake."""
    rule = db.get(PlaybookRule, rule_id)
    if rule is None:
        raise HTTPException(404, "playbook rule not found")
    db.delete(rule)
    db.commit()


@router.get("/trades/{trade_id}/rule-checks", response_model=list[TradeRuleCheckRead])
def get_trade_rule_checks(trade_id: int, db: Session = Depends(get_db)) -> list[TradeRuleCheck]:
    if db.get(Trade, trade_id) is None:
        raise HTTPException(404, "trade not found")
    return list(db.scalars(select(TradeRuleCheck).where(TradeRuleCheck.trade_id == trade_id)))


@router.put("/trades/{trade_id}/rule-checks", response_model=list[TradeRuleCheckRead])
def set_trade_rule_checks(trade_id: int, payload: list[TradeRuleCheckIn], db: Session = Depends(get_db)) -> list:
    """Replaces every rule check for this trade with exactly the set given —
    tick/untick state at review time (PRD §5.1)."""
    trade = db.get(Trade, trade_id)
    if trade is None:
        raise HTTPException(404, "trade not found")

    rule_ids = [c.rule_id for c in payload]
    if rule_ids:
        if trade.playbook_id is None:
            raise HTTPException(422, "trade has no playbook assigned")
        valid_count = db.scalar(
            select(func.count())
            .select_from(PlaybookRule)
            .where(PlaybookRule.id.in_(rule_ids), PlaybookRule.playbook_id == trade.playbook_id)
        )
        if valid_count != len(set(rule_ids)):
            raise HTTPException(422, "one or more rule_id values do not belong to this trade's playbook")

    db.execute(delete(TradeRuleCheck).where(TradeRuleCheck.trade_id == trade_id))
    checks = [TradeRuleCheck(trade_id=trade_id, rule_id=c.rule_id, followed=c.followed) for c in payload]
    db.add_all(checks)
    db.commit()
    return checks
