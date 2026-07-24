"""Edge report slicing — PRD §5.1.

"Each slice shows trade count, win rate, avg R, total R, expectancy. Grey
out any slice with fewer than 20 trades and label it low-confidence —
small-sample noise presented as insight is actively harmful."

avg_r/total_r are R-terms; expectancy is the slice's mean dollar P&L per
trade — the app's R/$ duality applied to the same table, not a duplicate
of avg_r.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

LOW_CONFIDENCE_THRESHOLD = 20

DIMENSIONS = ("root_symbol", "session", "day_of_week", "hold_time_bucket", "direction_label")


@dataclass
class SliceStat:
    key: str
    trade_count: int
    win_rate: float | None
    avg_r: float | None
    total_r: float | None
    expectancy: float | None
    low_confidence: bool


def slice_by(df: pd.DataFrame, dimension: str) -> list[SliceStat]:
    if dimension not in DIMENSIONS:
        raise ValueError(f"unsupported edge-report dimension: {dimension!r}")
    if df.empty or dimension not in df.columns:
        return []

    results: list[SliceStat] = []
    for key, group in df.groupby(dimension, dropna=True):
        r_values = group["r_multiple"].dropna()
        pnl_values = group["pnl_account"].dropna()
        wins = group["is_win"].dropna()
        trade_count = len(group)
        results.append(
            SliceStat(
                key=str(key),
                trade_count=trade_count,
                win_rate=float(wins.mean()) if len(wins) else None,
                avg_r=float(r_values.mean()) if len(r_values) else None,
                total_r=float(r_values.sum()) if len(r_values) else None,
                expectancy=float(pnl_values.mean()) if len(pnl_values) else None,
                low_confidence=trade_count < LOW_CONFIDENCE_THRESHOLD,
            )
        )
    return sorted(results, key=lambda s: s.key)


def build_edge_report(df: pd.DataFrame, dimensions: list[str] | None = None) -> dict[str, list[SliceStat]]:
    dims = dimensions or list(DIMENSIONS)
    return {dim: slice_by(df, dim) for dim in dims}
