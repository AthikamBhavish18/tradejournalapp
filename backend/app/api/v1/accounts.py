import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.account import Account, PropRuleset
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
