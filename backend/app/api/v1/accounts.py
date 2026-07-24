import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.account import Account, PropRuleset
from app.models.daily_stat import DailyStat
from app.models.execution import Execution
from app.models.journal import JournalEntry
from app.models.trade import Trade
from app.schemas.account import (
    AccountCreate,
    AccountRead,
    AccountUpdate,
    DrawdownOverrideUpdate,
    PropRulesetCreate,
    PropRulesetRead,
    PropRulesetUpdate,
)

router = APIRouter(tags=["accounts"])


@router.post("/prop-rulesets", response_model=PropRulesetRead, status_code=201)
def create_prop_ruleset(payload: PropRulesetCreate, db: Session = Depends(get_db)) -> PropRuleset:
    ruleset = PropRuleset(**payload.model_dump())
    db.add(ruleset)
    db.commit()
    db.refresh(ruleset)
    return ruleset


@router.get("/prop-rulesets", response_model=list[PropRulesetRead])
def list_prop_rulesets(db: Session = Depends(get_db)) -> list[PropRuleset]:
    return list(db.scalars(select(PropRuleset)))


@router.get("/prop-rulesets/{ruleset_id}", response_model=PropRulesetRead)
def get_prop_ruleset(ruleset_id: int, db: Session = Depends(get_db)) -> PropRuleset:
    ruleset = db.get(PropRuleset, ruleset_id)
    if ruleset is None:
        raise HTTPException(404, "prop ruleset not found")
    return ruleset


@router.patch("/prop-rulesets/{ruleset_id}", response_model=PropRulesetRead)
def update_prop_ruleset(ruleset_id: int, payload: PropRulesetUpdate, db: Session = Depends(get_db)) -> PropRuleset:
    ruleset = db.get(PropRuleset, ruleset_id)
    if ruleset is None:
        raise HTTPException(404, "prop ruleset not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(ruleset, field, value)
    db.commit()
    db.refresh(ruleset)
    return ruleset


@router.post("/accounts", response_model=AccountRead, status_code=201)
def create_account(payload: AccountCreate, db: Session = Depends(get_db)) -> Account:
    if payload.prop_ruleset_id is not None and db.get(PropRuleset, payload.prop_ruleset_id) is None:
        raise HTTPException(422, "prop_ruleset_id does not exist")
    account = Account(**payload.model_dump())
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


@router.get("/accounts", response_model=list[AccountRead])
def list_accounts(db: Session = Depends(get_db)) -> list[Account]:
    return list(db.scalars(select(Account)))


@router.get("/accounts/{account_id}", response_model=AccountRead)
def get_account(account_id: int, db: Session = Depends(get_db)) -> Account:
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(404, "account not found")
    return account


@router.patch("/accounts/{account_id}", response_model=AccountRead)
def update_account(account_id: int, payload: AccountUpdate, db: Session = Depends(get_db)) -> Account:
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(404, "account not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(account, field, value)
    db.commit()
    db.refresh(account)
    return account


@router.delete("/accounts/{account_id}", status_code=204)
def delete_account(account_id: int, db: Session = Depends(get_db)) -> None:
    """Hard delete, not the is_active retirement flag — this actually
    erases the account's history. account_id has no ON DELETE CASCADE
    (unlike trade_id, which attachments/rule-checks/tags cascade from), so
    children are deleted explicitly in FK-safe order: executions and trades
    first (trade deletion cascades attachments/rule-checks/tags), then the
    account-scoped rollups, then the account itself. Screenshot objects in
    S3 are not cleaned up here — a known gap, not silent data loss risk."""
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(404, "account not found")

    db.execute(delete(Execution).where(Execution.account_id == account_id))
    db.execute(delete(Trade).where(Trade.account_id == account_id))
    db.execute(delete(DailyStat).where(DailyStat.account_id == account_id))
    db.execute(delete(JournalEntry).where(JournalEntry.account_id == account_id))
    db.delete(account)
    db.commit()


@router.post("/accounts/{account_id}/drawdown-override", response_model=AccountRead)
def set_drawdown_override(account_id: int, payload: DrawdownOverrideUpdate, db: Session = Depends(get_db)) -> Account:
    """PRD §3 known limitation — reconcile the computed (always-estimated)
    trailing-drawdown distance against what the broker's own dashboard
    shows. Passing null clears the override and falls back to the estimate."""
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(404, "account not found")
    account.manual_drawdown_remaining = payload.manual_drawdown_remaining
    account.manual_drawdown_updated_at = dt.datetime.now(dt.timezone.utc) if payload.manual_drawdown_remaining is not None else None
    db.commit()
    db.refresh(account)
    return account
