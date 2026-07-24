"""NinjaTrader adapter — PRD §4.

Must be pointed at the *Executions* export, not *Trade Performance* — the
latter has already grouped fills into trades using NinjaTrader's own logic,
which will conflict with this app's grouper (PRD §2.2). There is no way to
distinguish the two export types from column headers alone if the user
exports the wrong report, so this only guards what it can: recognising the
Executions report's columns. If someone hands us a re-grouped export, it'll
still "work" (each row imports as one execution) but silently produce wrong
trades — worth flagging in the review-screen copy at the API/UI layer, not
something this adapter can detect on its own.

Assumed columns (NT8 Executions export): Instrument, Action, Quantity,
Price, Time, Commission, Order ID. Verify against a real export before
production use — see tradovate.py's docstring for the same caveat.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
from decimal import Decimal, InvalidOperation

from app.importers.base import RawExecution
from app.models.enums import Side

REQUIRED_HEADERS = {"Instrument", "Action", "Quantity", "Price", "Time"}
TIMESTAMP_FORMATS = ("%m/%d/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S")


class NinjaTraderAdapter:
    source_name = "ninjatrader"

    @staticmethod
    def detect(headers: list[str]) -> bool:
        return REQUIRED_HEADERS.issubset(set(headers))

    @staticmethod
    def parse(content: str) -> list[RawExecution]:
        reader = csv.DictReader(io.StringIO(content))
        executions: list[RawExecution] = []
        for row in reader:
            try:
                side = Side.BUY if row["Action"].strip().upper().startswith("B") else Side.SELL
                executed_at = _parse_timestamp(row["Time"].strip())
                executions.append(
                    RawExecution(
                        raw_symbol=row["Instrument"].strip(),
                        side=side,
                        quantity=Decimal(row["Quantity"].strip()),
                        price=Decimal(row["Price"].strip()),
                        executed_at=executed_at,
                        commission=_decimal_or_zero(row.get("Commission")),
                        external_id=(row.get("Order ID") or row.get("ID") or "").strip() or None,
                        raw_row=row,
                    )
                )
            except (KeyError, InvalidOperation, ValueError):
                continue
        return executions


def _parse_timestamp(raw: str) -> dt.datetime:
    for fmt in TIMESTAMP_FORMATS:
        try:
            return dt.datetime.strptime(raw, fmt)
        except ValueError:
            continue
    raise ValueError(f"unrecognised timestamp format: {raw!r}")


def _decimal_or_zero(raw: str | None) -> Decimal:
    if not raw or not raw.strip():
        return Decimal(0)
    try:
        return Decimal(raw.strip())
    except InvalidOperation:
        return Decimal(0)
