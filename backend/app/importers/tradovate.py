"""Tradovate fill export adapter — PRD §4.

Assumed columns (Tradovate's "Fills" CSV export): Symbol, B/S, Qty, Price,
Fill Time, Fill ID, and an optional Fee/Commission column. Verify against a
real export before relying on this in production — Tradovate has changed
its export format before, and this was built from documented column names,
not a live sample. If the real headers differ, `detect()` simply won't
match and the row falls through to generic_csv (PRD §4: adapters never
cause a hard failure, they just don't claim files they don't recognise).

PRD §4: "Timestamps often lack timezone — must ask the user once and store
per-source." Fill Time here is parsed as a naive datetime; the pipeline
layer applies the user-supplied source timezone (see import_pipeline.py).
"""

from __future__ import annotations

import csv
import datetime as dt
import io
from decimal import Decimal, InvalidOperation

from app.importers.base import RawExecution
from app.models.enums import Side

REQUIRED_HEADERS = {"Symbol", "B/S", "Qty", "Price", "Fill Time"}
TIMESTAMP_FORMATS = ("%m/%d/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S")


class TradovateAdapter:
    source_name = "tradovate"

    @staticmethod
    def detect(headers: list[str]) -> bool:
        return REQUIRED_HEADERS.issubset(set(headers))

    @staticmethod
    def parse(content: str) -> list[RawExecution]:
        reader = csv.DictReader(io.StringIO(content))
        executions: list[RawExecution] = []
        for row in reader:
            try:
                side = Side.BUY if row["B/S"].strip().upper().startswith("B") else Side.SELL
                executed_at = _parse_timestamp(row["Fill Time"].strip())
                executions.append(
                    RawExecution(
                        raw_symbol=row["Symbol"].strip(),
                        side=side,
                        quantity=Decimal(row["Qty"].strip()),
                        price=Decimal(row["Price"].strip()),
                        executed_at=executed_at,
                        commission=_decimal_or_zero(row.get("Fee") or row.get("Commission")),
                        external_id=(row.get("Fill ID") or "").strip() or None,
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


def _decimal_or_zero(raw: str | None) -> Decimal:
    if not raw or not raw.strip():
        return Decimal(0)
    try:
        return Decimal(raw.strip())
    except InvalidOperation:
        return Decimal(0)
