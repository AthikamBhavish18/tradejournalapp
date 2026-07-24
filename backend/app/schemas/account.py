import datetime as dt
from decimal import Decimal

from pydantic import BaseModel

from app.models.enums import AccountKind, TrailingDdBasis
from app.schemas.common import ORMModel


class PropRulesetCreate(BaseModel):
    name: str
    firm: str
    trailing_dd_amount: Decimal | None = None
    trailing_dd_basis: TrailingDdBasis | None = None
    trailing_locks_at_breakeven: bool = False
    daily_loss_limit: Decimal | None = None
    profit_target: Decimal | None = None
    consistency_pct: Decimal | None = None
    max_contracts: int | None = None
    notes: str | None = None


class PropRulesetUpdate(BaseModel):
    name: str | None = None
    firm: str | None = None
    trailing_dd_amount: Decimal | None = None
    trailing_dd_basis: TrailingDdBasis | None = None
    trailing_locks_at_breakeven: bool | None = None
    daily_loss_limit: Decimal | None = None
    profit_target: Decimal | None = None
    consistency_pct: Decimal | None = None
    max_contracts: int | None = None
    notes: str | None = None


class PropRulesetRead(ORMModel):
    id: int
    name: str
    firm: str
    trailing_dd_amount: Decimal | None
    trailing_dd_basis: TrailingDdBasis | None
    trailing_locks_at_breakeven: bool
    daily_loss_limit: Decimal | None
    profit_target: Decimal | None
    consistency_pct: Decimal | None
    max_contracts: int | None
    notes: str | None


class AccountCreate(BaseModel):
    name: str
    broker: str
    kind: AccountKind
    currency: str
    starting_balance: Decimal
    prop_ruleset_id: int | None = None
    is_active: bool = True


class AccountUpdate(BaseModel):
    name: str | None = None
    broker: str | None = None
    kind: AccountKind | None = None
    currency: str | None = None
    starting_balance: Decimal | None = None
    prop_ruleset_id: int | None = None
    is_active: bool | None = None


class AccountRead(ORMModel):
    id: int
    name: str
    broker: str
    kind: AccountKind
    currency: str
    starting_balance: Decimal
    prop_ruleset_id: int | None
    is_active: bool
    manual_drawdown_remaining: Decimal | None
    manual_drawdown_updated_at: dt.datetime | None


class DrawdownOverrideUpdate(BaseModel):
    """PRD §3 known limitation: lets the user reconcile the computed
    (always-estimated) trailing-drawdown distance against what their
    broker's own dashboard actually shows. Null clears the override."""

    manual_drawdown_remaining: Decimal | None
