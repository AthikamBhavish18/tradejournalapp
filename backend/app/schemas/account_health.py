import datetime as dt
from decimal import Decimal

from app.schemas.common import ORMModel


class TrailingDrawdownRead(ORMModel):
    high_water_mark: Decimal
    floor: Decimal
    current_equity: Decimal
    distance_to_floor: Decimal
    trailing_dd_amount: Decimal
    is_estimate: bool
    manual_override_remaining: Decimal | None
    manual_override_at: dt.datetime | None


class DailyLossRead(ORMModel):
    session_date: dt.date
    loss_today: Decimal
    limit: Decimal
    pct_consumed: Decimal
    level: str


class ProfitTargetRead(ORMModel):
    current_profit: Decimal
    target: Decimal
    pct_complete: Decimal


class ConsistencyRead(ORMModel):
    total_profit: Decimal
    worst_day_date: dt.date | None
    worst_day_profit: Decimal
    worst_day_pct: Decimal | None
    limit_pct: Decimal
    is_compliant: bool
    additional_profit_needed: Decimal | None


class ContractLimitViolationRead(ORMModel):
    trade_id: int
    root_symbol: str
    max_quantity: Decimal
    limit: Decimal


class CorrelatedExposureGroupRead(ORMModel):
    correlation_group: str
    total_risk: Decimal
    trade_ids: list[int]


class AccountHealthResponse(ORMModel):
    has_prop_ruleset: bool
    trailing_drawdown: TrailingDrawdownRead | None
    daily_loss: DailyLossRead | None
    profit_target: ProfitTargetRead | None
    consistency: ConsistencyRead | None
    contract_violations: list[ContractLimitViolationRead]
    correlated_exposure: list[CorrelatedExposureGroupRead]
