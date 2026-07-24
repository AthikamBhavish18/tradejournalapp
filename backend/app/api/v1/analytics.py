import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics.edge_report import DIMENSIONS, build_edge_report
from app.analytics.equity_curve import compute_equity_curve
from app.analytics.mistake_cost import build_tagged_trades_frame, compute_mistake_cost
from app.analytics.rule_adherence import build_checks_frame, compute_playbook_adherence, compute_rule_adherence
from app.analytics.tilt import TiltFlag, TradeForTilt, detect_tilt
from app.analytics.trades_frame import build_trades_frame
from app.analytics.what_if import TradeForWhatIf, simulate_what_if
from app.core.db import get_db
from app.models.account import Account
from app.models.daily_stat import DailyStat
from app.models.enums import TagKind, TradeStatus
from app.models.playbook import Playbook, PlaybookRule, TradeRuleCheck
from app.models.tag import Tag, TradeTag
from app.models.trade import Trade
from app.schemas.analytics import (
    DailyStatRead,
    EdgeReportResponse,
    EquityPointRead,
    MistakeCostRead,
    RuleAdherenceResponse,
    SliceStatRead,
    TiltFlagRead,
    WhatIfPointRead,
    WhatIfResponse,
)

router = APIRouter(tags=["analytics"])


def _load_closed_trades_frame(db: Session, account_id: int):
    trades = list(
        db.scalars(select(Trade).where(Trade.account_id == account_id, Trade.status == TradeStatus.CLOSED))
    )
    records = [
        dict(
            trade_id=t.id,
            root_symbol=t.root_symbol,
            session=t.session.value if t.session else None,
            direction=t.direction,
            opened_at=t.opened_at,
            closed_at=t.closed_at,
            hold_seconds=t.hold_seconds,
            r_multiple=t.r_multiple,
            pnl_account=t.pnl_account,
        )
        for t in trades
    ]
    return build_trades_frame(records)


@router.get("/accounts/{account_id}/analytics/equity-curve", response_model=list[EquityPointRead])
def get_equity_curve(account_id: int, db: Session = Depends(get_db)) -> list:
    """PRD §5.1 — per-trade cumulative P&L/R with drawdown segments."""
    if db.get(Account, account_id) is None:
        raise HTTPException(404, "account not found")
    df = _load_closed_trades_frame(db, account_id)
    return compute_equity_curve(df)


@router.get("/accounts/{account_id}/analytics/calendar", response_model=list[DailyStatRead])
def get_calendar(
    account_id: int,
    year: int | None = None,
    month: int | None = None,
    db: Session = Depends(get_db),
) -> list[DailyStat]:
    """PRD §5.1 calendar heatmap — reads the daily_stat rollup directly
    (PRD §2.7), never recomputed from raw trades on page load."""
    if db.get(Account, account_id) is None:
        raise HTTPException(404, "account not found")
    if month is not None and year is None:
        raise HTTPException(422, "month requires year")

    stmt = select(DailyStat).where(DailyStat.account_id == account_id)
    if year is not None and month is not None:
        start = dt.date(year, month, 1)
        end = dt.date(year + 1, 1, 1) if month == 12 else dt.date(year, month + 1, 1)
        stmt = stmt.where(DailyStat.session_date >= start, DailyStat.session_date < end)
    elif year is not None:
        stmt = stmt.where(DailyStat.session_date >= dt.date(year, 1, 1), DailyStat.session_date < dt.date(year + 1, 1, 1))
    return list(db.scalars(stmt.order_by(DailyStat.session_date)))


@router.get("/accounts/{account_id}/analytics/edge-report", response_model=EdgeReportResponse)
def get_edge_report(
    account_id: int,
    dimensions: list[str] | None = Query(None),
    db: Session = Depends(get_db),
) -> EdgeReportResponse:
    """PRD §5.1 — performance sliced by session, instrument, day of week,
    hold-time bucket, direction. Slices under 20 trades are flagged
    low_confidence rather than hidden — visible, but labelled (PRD:
    "small-sample noise presented as insight is actively harmful")."""
    if db.get(Account, account_id) is None:
        raise HTTPException(404, "account not found")
    if dimensions:
        unknown = set(dimensions) - set(DIMENSIONS)
        if unknown:
            raise HTTPException(422, f"unsupported dimensions: {sorted(unknown)}")

    df = _load_closed_trades_frame(db, account_id)
    report = build_edge_report(df, dimensions)
    return EdgeReportResponse(
        dimensions={dim: [SliceStatRead.model_validate(s) for s in slices] for dim, slices in report.items()}
    )


@router.get("/accounts/{account_id}/analytics/rule-adherence", response_model=RuleAdherenceResponse)
def get_rule_adherence(account_id: int, db: Session = Depends(get_db)) -> RuleAdherenceResponse:
    """PRD §5.1 — "average R for rule-following vs rule-breaking trades, per
    playbook and per individual rule. The headline feature." Only trades
    with at least one rule check recorded carry a verdict; a trade nobody
    reviewed isn't silently counted as compliant."""
    if db.get(Account, account_id) is None:
        raise HTTPException(404, "account not found")

    rows = list(
        db.execute(
            select(
                Trade.id, Playbook.id, Playbook.name, PlaybookRule.id, PlaybookRule.text,
                TradeRuleCheck.followed, Trade.r_multiple, Trade.pnl_account,
            )
            .select_from(TradeRuleCheck)
            .join(Trade, Trade.id == TradeRuleCheck.trade_id)
            .join(PlaybookRule, PlaybookRule.id == TradeRuleCheck.rule_id)
            .join(Playbook, Playbook.id == PlaybookRule.playbook_id)
            .where(Trade.account_id == account_id, Trade.status == TradeStatus.CLOSED)
        )
    )
    records = [
        dict(
            trade_id=trade_id, playbook_id=playbook_id, playbook_name=playbook_name,
            rule_id=rule_id, rule_text=rule_text, followed=followed, r_multiple=r_multiple, pnl_account=pnl_account,
        )
        for trade_id, playbook_id, playbook_name, rule_id, rule_text, followed, r_multiple, pnl_account in rows
    ]
    df = build_checks_frame(records)
    return RuleAdherenceResponse(
        by_rule=compute_rule_adherence(df),
        by_playbook=compute_playbook_adherence(df),
    )


@router.get("/accounts/{account_id}/analytics/tilt", response_model=list[TiltFlagRead])
def get_tilt(
    account_id: int,
    revenge_window_minutes: float = Query(15, gt=0),
    consecutive_loss_threshold: int = Query(3, gt=0),
    db: Session = Depends(get_db),
) -> list[TiltFlag]:
    """PRD §5.2 — flag trades entered shortly after a loss at above-average
    size (revenge trading), and trades taken after N consecutive losses."""
    if db.get(Account, account_id) is None:
        raise HTTPException(404, "account not found")

    trades = list(
        db.scalars(
            select(Trade)
            .where(Trade.account_id == account_id, Trade.status == TradeStatus.CLOSED)
            .order_by(Trade.opened_at)
        )
    )
    inputs = [
        TradeForTilt(
            trade_id=t.id,
            opened_at=t.opened_at,
            closed_at=t.closed_at,
            pnl_account=t.pnl_account,
            max_quantity=t.max_quantity,
        )
        for t in trades
    ]
    return detect_tilt(
        inputs,
        revenge_window_minutes=revenge_window_minutes,
        consecutive_loss_threshold=consecutive_loss_threshold,
    )


@router.get("/accounts/{account_id}/analytics/mistake-cost", response_model=list[MistakeCostRead])
def get_mistake_cost(account_id: int, db: Session = Depends(get_db)) -> list:
    """PRD §5.2 — cumulative R/$ cost of each mistake-kind tag (moved stop,
    oversized, chased, revenge, no setup, ...) across closed trades."""
    if db.get(Account, account_id) is None:
        raise HTTPException(404, "account not found")

    rows = list(
        db.execute(
            select(Trade.id, Tag.id, Tag.name, Trade.r_multiple, Trade.pnl_account)
            .select_from(TradeTag)
            .join(Trade, Trade.id == TradeTag.trade_id)
            .join(Tag, Tag.id == TradeTag.tag_id)
            .where(Trade.account_id == account_id, Trade.status == TradeStatus.CLOSED, Tag.kind == TagKind.MISTAKE)
        )
    )
    records = [
        dict(trade_id=trade_id, tag_id=tag_id, tag_name=tag_name, r_multiple=r_multiple, pnl_account=pnl_account)
        for trade_id, tag_id, tag_name, r_multiple, pnl_account in rows
    ]
    df = build_tagged_trades_frame(records)
    return compute_mistake_cost(df)


@router.get("/accounts/{account_id}/analytics/what-if", response_model=WhatIfResponse)
def get_what_if(
    account_id: int,
    exclude_sessions: list[str] | None = Query(None),
    exclude_rule_breaking: bool = Query(False),
    db: Session = Depends(get_db),
) -> WhatIfResponse:
    """PRD §5.2 — what-if simulator: exclude a session and/or all
    rule-breaking trades, and compare the resulting equity curve to what
    actually happened."""
    if db.get(Account, account_id) is None:
        raise HTTPException(404, "account not found")

    trades = list(
        db.scalars(select(Trade).where(Trade.account_id == account_id, Trade.status == TradeStatus.CLOSED))
    )
    trade_ids = [t.id for t in trades]

    followed_by_trade: dict[int, list[bool]] = {}
    if trade_ids:
        for trade_id, followed in db.execute(
            select(TradeRuleCheck.trade_id, TradeRuleCheck.followed).where(TradeRuleCheck.trade_id.in_(trade_ids))
        ):
            followed_by_trade.setdefault(trade_id, []).append(followed)
    broke_rule_by_trade = {tid: not all(fs) for tid, fs in followed_by_trade.items()}

    inputs = [
        TradeForWhatIf(
            trade_id=t.id,
            closed_at=t.closed_at,
            pnl_account=t.pnl_account,
            r_multiple=t.r_multiple,
            session=t.session.value if t.session else None,
            broke_rule=broke_rule_by_trade.get(t.id),
        )
        for t in trades
    ]
    result = simulate_what_if(
        inputs,
        exclude_sessions=set(exclude_sessions) if exclude_sessions else None,
        exclude_rule_breaking=exclude_rule_breaking,
    )
    return WhatIfResponse(
        actual=[WhatIfPointRead.model_validate(p) for p in result.actual],
        simulated=[WhatIfPointRead.model_validate(p) for p in result.simulated],
        excluded_trade_count=result.excluded_trade_count,
    )
