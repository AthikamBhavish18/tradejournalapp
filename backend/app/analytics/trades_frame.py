"""Shapes closed-trade records into a pandas DataFrame with the derived
analytics dimensions — PRD §5.1 edge report: "sliced by session, instrument,
day of week, hold-time bucket, playbook, tag, direction."

Pure and DB-free like services/grouping.py: takes plain records in (dicts,
already pulled from the DB by the caller), returns a DataFrame. Decimal
columns are cast to float here — display-only aggregate stats, not the P&L
ledger itself, so the usual "never float money" rule (PRD §2.7 [1.1]) doesn't
apply; pandas' Decimal support is second-class enough that fighting it isn't
worth it for a groupby mean.
"""

from __future__ import annotations

from typing import TypedDict

import pandas as pd

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# (lower bound inclusive, upper bound exclusive, label)
HOLD_TIME_BUCKETS: list[tuple[float, float, str]] = [
    (0, 300, "<5m"),
    (300, 1800, "5-30m"),
    (1800, 7200, "30m-2h"),
    (7200, 86400, "2h-1d"),
    (86400, float("inf"), ">1d"),
]

FRAME_COLUMNS = [
    "trade_id", "root_symbol", "session", "direction", "opened_at", "closed_at",
    "hold_seconds", "r_multiple", "pnl_account",
]


class TradeRecord(TypedDict):
    trade_id: int
    root_symbol: str
    session: str | None
    direction: int
    opened_at: object  # tz-aware datetime
    closed_at: object  # tz-aware datetime
    hold_seconds: int | None
    r_multiple: object  # Decimal | None
    pnl_account: object  # Decimal | None


def bucket_hold_time(seconds: float | None) -> str | None:
    if seconds is None:
        return None
    for lo, hi, label in HOLD_TIME_BUCKETS:
        if lo <= seconds < hi:
            return label
    return None


def build_trades_frame(records: list[TradeRecord]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame(
            columns=FRAME_COLUMNS + ["day_of_week", "hold_time_bucket", "direction_label", "is_win"]
        )

    df = pd.DataFrame.from_records(records, columns=FRAME_COLUMNS)
    df["r_multiple"] = df["r_multiple"].apply(lambda v: float(v) if v is not None else None)
    df["pnl_account"] = df["pnl_account"].apply(lambda v: float(v) if v is not None else None)
    df["day_of_week"] = df["opened_at"].apply(lambda d: DAY_NAMES[d.weekday()])
    df["hold_time_bucket"] = df["hold_seconds"].apply(bucket_hold_time)
    df["direction_label"] = df["direction"].map({1: "long", -1: "short"})
    df["is_win"] = df["pnl_account"].apply(lambda v: v > 0 if v is not None else None)
    return df
