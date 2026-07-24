import datetime as dt
from decimal import Decimal

from pydantic import BaseModel

from app.schemas.common import ORMModel


class PreviewRowRead(ORMModel):
    """Mirrors services.import_pipeline.PreviewRow — one row of the review
    screen (PRD §4: row count, detected instruments, unrecognised symbols,
    duplicates skipped, all visible before anything is committed)."""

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


class PreviewRowIn(BaseModel):
    """Same shape as PreviewRowRead, accepted back from the client on
    commit — the review payload the user saw *is* the confirmation."""

    row_index: int
    raw_symbol: str
    root_symbol: str | None = None
    contract_symbol: str | None = None
    instrument_id: int | None = None
    side: str
    quantity: Decimal
    price: Decimal
    executed_at: dt.datetime
    fee: Decimal = Decimal(0)
    commission: Decimal = Decimal(0)
    external_id: str | None = None
    dedupe_hash: str | None = None
    is_unrecognized_symbol: bool = False
    is_duplicate: bool = False


class ImportPreviewResponse(ORMModel):
    source: str
    filename: str
    row_count: int
    date_range: tuple[dt.date, dt.date] | None
    detected_root_symbols: list[str]
    unrecognized_symbols: list[str]
    duplicate_count: int
    rows: list[PreviewRowRead]


class CommitImportRequest(BaseModel):
    account_id: int
    source: str
    filename: str
    rows: list[PreviewRowIn]


class ImportResultResponse(ORMModel):
    batch_id: int
    imported_count: int
    skipped_count: int
