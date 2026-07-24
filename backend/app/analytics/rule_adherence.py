"""Rule adherence analysis — PRD §5.1: "average R for rule-following vs
rule-breaking trades, per playbook and per individual rule. The headline
feature."

Pure and DB-free like the rest of app/analytics — takes a flat table (one
row per trade × checked rule) and returns two views of the same data:
per-rule (does following *this specific* rule correlate with better R?) and
per-playbook (collapsed to one verdict per trade — did it break *any*
checked rule?). Trades with no rule checks recorded carry no adherence
verdict and are excluded upstream, not silently counted as "followed."
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

CHECKS_COLUMNS = [
    "trade_id", "playbook_id", "playbook_name", "rule_id", "rule_text", "followed", "r_multiple", "pnl_account",
]


@dataclass
class AdherenceStat:
    trade_count: int
    win_rate: float | None
    avg_r: float | None
    total_r: float | None


@dataclass
class RuleAdherenceRow:
    rule_id: int
    rule_text: str
    followed: AdherenceStat
    broke: AdherenceStat


@dataclass
class PlaybookAdherenceRow:
    playbook_id: int
    playbook_name: str
    followed: AdherenceStat  # every checked rule was followed
    broke: AdherenceStat  # at least one checked rule was broken


def build_checks_frame(records: list[dict]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame(columns=CHECKS_COLUMNS + ["is_win"])
    df = pd.DataFrame.from_records(records, columns=CHECKS_COLUMNS)
    df["r_multiple"] = df["r_multiple"].apply(lambda v: float(v) if v is not None else None)
    df["pnl_account"] = df["pnl_account"].apply(lambda v: float(v) if v is not None else None)
    df["is_win"] = df["pnl_account"].apply(lambda v: v > 0 if v is not None else None)
    return df


def _stat(group: pd.DataFrame) -> AdherenceStat:
    r = group["r_multiple"].dropna()
    wins = group["is_win"].dropna()
    return AdherenceStat(
        trade_count=len(group),
        win_rate=float(wins.mean()) if len(wins) else None,
        avg_r=float(r.mean()) if len(r) else None,
        total_r=float(r.sum()) if len(r) else None,
    )


_EMPTY_STAT = AdherenceStat(trade_count=0, win_rate=None, avg_r=None, total_r=None)


def compute_rule_adherence(df: pd.DataFrame) -> list[RuleAdherenceRow]:
    if df.empty:
        return []
    rows: list[RuleAdherenceRow] = []
    for (rule_id, rule_text), group in df.groupby(["rule_id", "rule_text"], dropna=True):
        followed = group[group["followed"]]
        broke = group[~group["followed"]]
        rows.append(
            RuleAdherenceRow(
                rule_id=int(rule_id),
                rule_text=str(rule_text),
                followed=_stat(followed) if len(followed) else _EMPTY_STAT,
                broke=_stat(broke) if len(broke) else _EMPTY_STAT,
            )
        )
    return sorted(rows, key=lambda r: r.rule_id)


def compute_playbook_adherence(df: pd.DataFrame) -> list[PlaybookAdherenceRow]:
    if df.empty:
        return []
    # collapse to one row per trade: did it break any checked rule?
    per_trade = df.groupby(["trade_id", "playbook_id", "playbook_name"], dropna=True).agg(
        all_followed=("followed", "all"), r_multiple=("r_multiple", "first"), pnl_account=("pnl_account", "first")
    ).reset_index()
    per_trade["is_win"] = per_trade["pnl_account"].apply(lambda v: v > 0 if v is not None else None)

    rows: list[PlaybookAdherenceRow] = []
    for (playbook_id, playbook_name), group in per_trade.groupby(["playbook_id", "playbook_name"], dropna=True):
        followed = group[group["all_followed"]]
        broke = group[~group["all_followed"]]
        rows.append(
            PlaybookAdherenceRow(
                playbook_id=int(playbook_id),
                playbook_name=str(playbook_name),
                followed=_stat(followed) if len(followed) else _EMPTY_STAT,
                broke=_stat(broke) if len(broke) else _EMPTY_STAT,
            )
        )
    return sorted(rows, key=lambda r: r.playbook_id)
