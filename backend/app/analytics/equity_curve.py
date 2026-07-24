"""Equity curve + drawdown series — PRD §5.1 ("equity curve with drawdown
segments highlighted") and §7 ("window functions do the equity curve and
drawdown series" — cumsum/cummax here are pandas' vectorised equivalent).

Per-trade granularity (closed_at ordered), not per-day — the calendar
heatmap already owns the daily view (daily_stat rollup); this is the
finer-grained chart. Both R and $ series are computed since R is the
default display unit app-wide (PRD §2.5) but $ is one toggle away.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass
class EquityPoint:
    trade_id: int
    closed_at: object  # tz-aware datetime
    net_pnl: float
    cumulative_pnl: float
    high_water_mark: float
    drawdown: float
    r_multiple: float | None
    cumulative_r: float
    high_water_mark_r: float
    drawdown_r: float


def compute_equity_curve(df: pd.DataFrame) -> list[EquityPoint]:
    if df.empty:
        return []

    d = df.sort_values("closed_at").reset_index(drop=True)
    pnl = d["pnl_account"].fillna(0.0)
    cumulative_pnl = pnl.cumsum()
    high_water_mark = cumulative_pnl.cummax()
    drawdown = cumulative_pnl - high_water_mark

    r = d["r_multiple"].fillna(0.0)
    cumulative_r = r.cumsum()
    high_water_mark_r = cumulative_r.cummax()
    drawdown_r = cumulative_r - high_water_mark_r

    points: list[EquityPoint] = []
    for i in range(len(d)):
        points.append(
            EquityPoint(
                trade_id=int(d.loc[i, "trade_id"]),
                closed_at=d.loc[i, "closed_at"],
                net_pnl=float(pnl.iloc[i]),
                cumulative_pnl=float(cumulative_pnl.iloc[i]),
                high_water_mark=float(high_water_mark.iloc[i]),
                drawdown=float(drawdown.iloc[i]),
                r_multiple=(float(d.loc[i, "r_multiple"]) if pd.notna(d.loc[i, "r_multiple"]) else None),
                cumulative_r=float(cumulative_r.iloc[i]),
                high_water_mark_r=float(high_water_mark_r.iloc[i]),
                drawdown_r=float(drawdown_r.iloc[i]),
            )
        )
    return points
