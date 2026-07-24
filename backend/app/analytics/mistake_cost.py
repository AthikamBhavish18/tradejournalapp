"""Mistake costing — PRD §5.2: "tag trades with a mistake kind (moved stop,
oversized, chased, revenge, no setup) and see the cumulative R/$ cost of
each pattern over time."

Pure and DB-free, same discipline as the rest of app/analytics. Input is a
flat table (one row per trade x mistake tag) — a trade tagged with two
mistakes contributes its full R/pnl to both tags' totals, same "collapse
happens upstream, not here" shape as rule_adherence's checks frame.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

TAGGED_TRADES_COLUMNS = ["trade_id", "tag_id", "tag_name", "r_multiple", "pnl_account"]


@dataclass
class MistakeCost:
    tag_id: int
    tag_name: str
    trade_count: int
    total_r: float | None
    total_pnl: float | None
    avg_r: float | None


def build_tagged_trades_frame(records: list[dict]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame(columns=TAGGED_TRADES_COLUMNS)
    df = pd.DataFrame.from_records(records, columns=TAGGED_TRADES_COLUMNS)
    df["r_multiple"] = df["r_multiple"].apply(lambda v: float(v) if v is not None else None)
    df["pnl_account"] = df["pnl_account"].apply(lambda v: float(v) if v is not None else None)
    return df


def compute_mistake_cost(df: pd.DataFrame) -> list[MistakeCost]:
    if df.empty:
        return []
    rows: list[MistakeCost] = []
    for (tag_id, tag_name), group in df.groupby(["tag_id", "tag_name"], dropna=True):
        r = group["r_multiple"].dropna()
        pnl = group["pnl_account"].dropna()
        rows.append(
            MistakeCost(
                tag_id=int(tag_id),
                tag_name=str(tag_name),
                trade_count=len(group),
                total_r=float(r.sum()) if len(r) else None,
                total_pnl=float(pnl.sum()) if len(pnl) else None,
                avg_r=float(r.mean()) if len(r) else None,
            )
        )
    return sorted(rows, key=lambda row: (row.total_r if row.total_r is not None else 0.0))
