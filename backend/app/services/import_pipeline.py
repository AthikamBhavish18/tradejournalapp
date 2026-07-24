"""Import pipeline — PRD §4.

Ties the DB-free adapters (app/importers/) and the DB-free symbol parser
(symbol_parser.py) to the database: resolves raw symbols against the
instrument reference table, localises naive timestamps to the user-supplied
source timezone, flags duplicates and unrecognised symbols, and inserts.

Two-step, stateless between requests: `build_preview` never writes to the
database — it hands back the full row-by-row result (including flagged
rows) so the API layer can round-trip it to the client for the mandatory
review screen (PRD §4: "Always show a review screen before committing...
Never silently import"). `commit_import` takes back exactly the rows the
user confirmed and performs the actual insert + regroup. There's no
server-side staging table for the in-between state — the review payload
*is* the state, held by the client between the two calls.
"""

from __future__ import annotations

import datetime as dt
import hashlib
from dataclasses import dataclass, field
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.importers.base import RawExecution
from app.importers.registry import detect_adapter, get_adapter
from app.models.enums import ImportStatus, InstrumentKind, Side
from app.models.execution import Execution
from app.models.import_batch import ImportBatch
from app.models.instrument import Instrument
from app.services import trade_sync
from app.services.symbol_parser import ParsedSymbol, SymbolParseError, parse_symbol


def compute_dedupe_hash(
    account_id: int, contract_symbol: str, side: str, quantity: Decimal, price: Decimal, executed_at: dt.datetime
) -> str:
    """PRD §4 fallback dedup key for rows with no external_id: a hash of
    (account, symbol, side, qty, price, timestamp). Quantity/price are
    normalised through str(Decimal) so trailing-zero formatting differences
    between two exports of the same fill still hash identically."""
    parts = "|".join(
        [str(account_id), contract_symbol, side, str(Decimal(quantity)), str(Decimal(price)), executed_at.isoformat()]
    )
    return hashlib.sha256(parts.encode()).hexdigest()


@dataclass
class PreviewRow:
    row_index: int
    raw_symbol: str
    root_symbol: str | None
    contract_symbol: str | None
    instrument_id: int | None
    side: str
    quantity: Decimal
    price: Decimal
    executed_at: dt.datetime
    fee: Decimal
    commission: Decimal
    external_id: str | None
    dedupe_hash: str | None
    is_unrecognized_symbol: bool
    is_duplicate: bool

    @property
    def is_importable(self) -> bool:
        return not self.is_unrecognized_symbol and not self.is_duplicate


@dataclass
class ImportPreview:
    source: str
    filename: str
    row_count: int  # rows the adapter could parse structurally
    date_range: tuple[dt.date, dt.date] | None
    detected_root_symbols: list[str]
    unrecognized_symbols: list[str]
    duplicate_count: int
    rows: list[PreviewRow] = field(default_factory=list)


def _instrument_roots(db: Session) -> tuple[dict[str, Instrument], set[str], set[str]]:
    instruments = list(db.scalars(select(Instrument)))
    by_root = {i.root_symbol: i for i in instruments}
    futures_roots = {i.root_symbol for i in instruments if i.kind == InstrumentKind.FUTURES}
    forex_roots = {i.root_symbol for i in instruments if i.kind == InstrumentKind.FOREX}
    return by_root, futures_roots, forex_roots


def _localize(executed_at: dt.datetime, source_timezone: str) -> dt.datetime:
    if executed_at.tzinfo is not None:
        return executed_at
    try:
        tz = ZoneInfo(source_timezone)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"unknown timezone: {source_timezone!r}") from exc
    return executed_at.replace(tzinfo=tz)


def parse_raw_rows(content: str, source: str | None, headers: list[str]) -> tuple[str, list[RawExecution]]:
    """Detects (or validates) the adapter and parses the file. Returns the
    resolved source name alongside the parsed rows."""
    if source:
        adapter = get_adapter(source)
        if adapter is None:
            raise ValueError(f"unknown import source: {source!r}")
    else:
        adapter = detect_adapter(headers)
        if adapter is None:
            raise ValueError("could not detect an import source from these headers — select one explicitly")
    return adapter.source_name, adapter.parse(content)


def build_preview(
    db: Session,
    account_id: int,
    source: str | None,
    filename: str,
    content: str,
    source_timezone: str = "UTC",
) -> ImportPreview:
    reader_headers = content.splitlines()[0].split(",") if content.strip() else []
    source_name, raw_rows = parse_raw_rows(content, source, reader_headers)

    by_root, futures_roots, forex_roots = _instrument_roots(db)

    existing_external_ids = {
        ex.external_id
        for ex in db.scalars(
            select(Execution).where(Execution.account_id == account_id, Execution.external_id.is_not(None))
        )
    }
    existing_dedupe_hashes = {
        ex.dedupe_hash
        for ex in db.scalars(
            select(Execution).where(Execution.account_id == account_id, Execution.dedupe_hash.is_not(None))
        )
    }

    rows: list[PreviewRow] = []
    unrecognized: dict[str, None] = {}  # dict-as-ordered-set: preserves first-seen order
    detected_roots: dict[str, None] = {}
    seen_dedupe_hashes_this_batch: set[str] = set()
    seen_external_ids_this_batch: set[str] = set()

    for i, raw in enumerate(raw_rows):
        executed_at = _localize(raw.executed_at, source_timezone)

        parsed: ParsedSymbol | None
        try:
            parsed = parse_symbol(raw.raw_symbol, futures_roots, forex_roots)
        except SymbolParseError:
            parsed = None
            unrecognized[raw.raw_symbol] = None

        instrument = by_root.get(parsed.root_symbol) if parsed else None
        dedupe_hash = None
        is_duplicate = False

        if raw.external_id:
            is_duplicate = (
                raw.external_id in existing_external_ids or raw.external_id in seen_external_ids_this_batch
            )
            seen_external_ids_this_batch.add(raw.external_id)
        elif parsed is not None:
            dedupe_hash = compute_dedupe_hash(
                account_id, parsed.contract_symbol, raw.side.value, raw.quantity, raw.price, executed_at
            )
            is_duplicate = dedupe_hash in existing_dedupe_hashes or dedupe_hash in seen_dedupe_hashes_this_batch
            seen_dedupe_hashes_this_batch.add(dedupe_hash)

        if parsed is not None:
            detected_roots[parsed.root_symbol] = None

        rows.append(
            PreviewRow(
                row_index=i,
                raw_symbol=raw.raw_symbol,
                root_symbol=parsed.root_symbol if parsed else None,
                contract_symbol=parsed.contract_symbol if parsed else None,
                instrument_id=instrument.id if instrument else None,
                side=raw.side.value,
                quantity=raw.quantity,
                price=raw.price,
                executed_at=executed_at,
                fee=raw.fee,
                commission=raw.commission,
                external_id=raw.external_id,
                dedupe_hash=dedupe_hash,
                is_unrecognized_symbol=parsed is None,
                is_duplicate=is_duplicate,
            )
        )

    date_range = None
    if rows:
        dates = [r.executed_at.date() for r in rows]
        date_range = (min(dates), max(dates))

    return ImportPreview(
        source=source_name,
        filename=filename,
        row_count=len(rows),
        date_range=date_range,
        detected_root_symbols=list(detected_roots),
        unrecognized_symbols=list(unrecognized),
        duplicate_count=sum(1 for r in rows if r.is_duplicate),
        rows=rows,
    )


@dataclass
class ImportResult:
    batch_id: int
    imported_count: int
    skipped_count: int


def commit_import(
    db: Session,
    account_id: int,
    source: str,
    filename: str,
    rows: list[PreviewRow],
) -> ImportResult:
    """Inserts exactly the rows the client confirmed. Re-validates
    duplicates and unrecognised symbols against the current DB state rather
    than trusting the client's flags — the preview could be stale by the
    time the user clicks confirm (PRD §4: dedup is mandatory, not advisory).
    """
    existing_external_ids = {
        ex.external_id
        for ex in db.scalars(
            select(Execution).where(Execution.account_id == account_id, Execution.external_id.is_not(None))
        )
    }
    existing_dedupe_hashes = {
        ex.dedupe_hash
        for ex in db.scalars(
            select(Execution).where(Execution.account_id == account_id, Execution.dedupe_hash.is_not(None))
        )
    }

    affected_contracts: set[str] = set()
    imported = 0
    skipped = 0

    for row in rows:
        if row.is_unrecognized_symbol or row.instrument_id is None or row.contract_symbol is None:
            skipped += 1
            continue
        if row.external_id and row.external_id in existing_external_ids:
            skipped += 1
            continue
        if not row.external_id and row.dedupe_hash and row.dedupe_hash in existing_dedupe_hashes:
            skipped += 1
            continue

        db.add(
            Execution(
                account_id=account_id,
                instrument_id=row.instrument_id,
                contract_symbol=row.contract_symbol,
                side=Side(row.side),
                quantity=row.quantity,
                price=row.price,
                executed_at=row.executed_at,
                fee=row.fee,
                commission=row.commission,
                external_id=row.external_id,
                dedupe_hash=row.dedupe_hash,
            )
        )
        if row.external_id:
            existing_external_ids.add(row.external_id)
        if row.dedupe_hash:
            existing_dedupe_hashes.add(row.dedupe_hash)
        affected_contracts.add(row.contract_symbol)
        imported += 1

    batch = ImportBatch(
        source=source,
        filename=filename,
        uploaded_at=dt.datetime.now(dt.timezone.utc),
        row_count=len(rows),
        imported_count=imported,
        skipped_count=skipped,
        status=ImportStatus.IMPORTED,
    )
    db.add(batch)
    db.flush()

    for contract_symbol in affected_contracts:
        trade_sync.sync_trades_for_contract(db, account_id, contract_symbol)

    db.flush()
    return ImportResult(batch_id=batch.id, imported_count=imported, skipped_count=skipped)
