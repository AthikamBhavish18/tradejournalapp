"""Tradovate "Performance" export adapter — PRD §4.

Tradovate's Performance/P&L report is a different shape from its Fills
export (tradovate.py): each row is an already-paired round-trip trade
(buyFillId + sellFillId, buyPrice + sellPrice, boughtTimestamp +
soldTimestamp, a precomputed pnl) rather than one row per individual fill.
Importing it as-is would bypass this app's own grouping engine entirely —
instead, each row is split back into the two raw fills
services/grouping.py expects, so the app derives direction, R, and session
itself rather than trusting Tradovate's own pairing. Direction is inferred
from which timestamp came first (bought-then-sold = the position was
opened long; sold-then-bought = opened short) — Performance rows never
state direction directly.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
from decimal import Decimal, InvalidOperation

from app.importers.base import RawExecution
from app.models.enums import Side

REQUIRED_HEADERS = {
    "symbol", "buyFillId", "sellFillId", "qty", "buyPrice", "sellPrice", "boughtTimestamp", "soldTimestamp",
}
TIMESTAMP_FORMATS = ("%m/%d/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S")


class TradovatePerformanceAdapter:
    source_name = "tradovate_performance"

    @staticmethod
    def detect(headers: list[str]) -> bool:
        return REQUIRED_HEADERS.issubset(set(headers))

    @staticmethod
    def parse(content: str) -> list[RawExecution]:
        reader = csv.DictReader(io.StringIO(content))
        executions: list[RawExecution] = []
        for row in reader:
            try:
                symbol = row["symbol"].strip()
                qty = Decimal(row["qty"].strip())
                buy_price = Decimal(row["buyPrice"].strip())
                sell_price = Decimal(row["sellPrice"].strip())
                bought_at = _parse_timestamp(row["boughtTimestamp"].strip())
                sold_at = _parse_timestamp(row["soldTimestamp"].strip())
                buy_id = (row.get("buyFillId") or "").strip() or None
                sell_id = (row.get("sellFillId") or "").strip() or None

                executions.append(
                    RawExecution(
                        raw_symbol=symbol,
                        side=Side.BUY,
                        quantity=qty,
                        price=buy_price,
                        executed_at=bought_at,
                        external_id=buy_id,
                        raw_row=row,
                    )
                )
                executions.append(
                    RawExecution(
                        raw_symbol=symbol,
                        side=Side.SELL,
                        quantity=qty,
                        price=sell_price,
                        executed_at=sold_at,
                        external_id=sell_id,
                        raw_row=row,
                    )
                )
            except (KeyError, InvalidOperation, ValueError):
                continue  # malformed row — pipeline-level row_count vs parsed-count surfaces this
        return executions


def _parse_timestamp(raw: str) -> dt.datetime:
    for fmt in TIMESTAMP_FORMATS:
        try:
            return dt.datetime.strptime(raw, fmt)
        except ValueError:
            continue
    raise ValueError(f"unrecognised timestamp format: {raw!r}")
