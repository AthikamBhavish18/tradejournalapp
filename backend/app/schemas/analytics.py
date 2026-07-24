import datetime as dt
from decimal import Decimal

from app.schemas.common import ORMModel


class EquityPointRead(ORMModel):
    trade_id: int
    closed_at: dt.datetime
    net_pnl: float
    cumulative_pnl: float
    high_water_mark: float
    drawdown: float
    r_multiple: float | None
    cumulative_r: float
    high_water_mark_r: float
    drawdown_r: float


class DailyStatRead(ORMModel):
    session_date: dt.date
    net_pnl: Decimal
    net_r: Decimal | None
    trade_count: int
    win_count: int
    gross_win: Decimal
    gross_loss: Decimal
    high_water_mark: Decimal | None
    dd_remaining: Decimal | None


class SliceStatRead(ORMModel):
    key: str
    trade_count: int
    win_rate: float | None
    avg_r: float | None
    total_r: float | None
    expectancy: float | None
    low_confidence: bool


class EdgeReportResponse(ORMModel):
    dimensions: dict[str, list[SliceStatRead]]


class AdherenceStatRead(ORMModel):
    trade_count: int
    win_rate: float | None
    avg_r: float | None
    total_r: float | None


class RuleAdherenceRead(ORMModel):
    rule_id: int
    rule_text: str
    followed: AdherenceStatRead
    broke: AdherenceStatRead


class PlaybookAdherenceRead(ORMModel):
    playbook_id: int
    playbook_name: str
    followed: AdherenceStatRead
    broke: AdherenceStatRead


class RuleAdherenceResponse(ORMModel):
    by_rule: list[RuleAdherenceRead]
    by_playbook: list[PlaybookAdherenceRead]


class TiltFlagRead(ORMModel):
    trade_id: int
    revenge_flag: bool
    consecutive_loss_flag: bool
    minutes_since_prior_loss: float | None
    consecutive_losses_before: int


class MistakeCostRead(ORMModel):
    tag_id: int
    tag_name: str
    trade_count: int
    total_r: float | None
    total_pnl: float | None
    avg_r: float | None


class WhatIfPointRead(ORMModel):
    trade_id: int
    closed_at: dt.datetime
    cumulative_pnl: float
    cumulative_r: float


class WhatIfResponse(ORMModel):
    actual: list[WhatIfPointRead]
    simulated: list[WhatIfPointRead]
    excluded_trade_count: int
