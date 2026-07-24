from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.account import Account
from app.schemas.imports import CommitImportRequest, ImportPreviewResponse, ImportResultResponse
from app.services import daily_stat_sync
from app.services import import_pipeline as pipeline

router = APIRouter(tags=["imports"])


@router.post("/imports/preview", response_model=ImportPreviewResponse)
async def preview_import(
    account_id: int = Form(...),
    source: str | None = Form(None),
    source_timezone: str = Form("UTC"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> pipeline.ImportPreview:
    """PRD §4 — parses and normalises the upload but writes nothing. The
    response is the entire review screen payload; nothing is committed
    until the client posts it back to /imports/commit."""
    if db.get(Account, account_id) is None:
        raise HTTPException(422, "account_id does not exist")

    raw_bytes = await file.read()
    try:
        content = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(422, "file is not valid UTF-8 text") from None

    try:
        return pipeline.build_preview(
            db,
            account_id=account_id,
            source=source,
            filename=file.filename or "upload.csv",
            content=content,
            source_timezone=source_timezone,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@router.post("/imports/commit", response_model=ImportResultResponse)
def commit_import(payload: CommitImportRequest, db: Session = Depends(get_db)) -> pipeline.ImportResult:
    """PRD §4 — inserts exactly the rows the user confirmed on the review
    screen, then regroups every contract those fills touched."""
    if db.get(Account, payload.account_id) is None:
        raise HTTPException(422, "account_id does not exist")

    rows = [
        pipeline.PreviewRow(
            row_index=r.row_index,
            raw_symbol=r.raw_symbol,
            root_symbol=r.root_symbol,
            contract_symbol=r.contract_symbol,
            instrument_id=r.instrument_id,
            side=r.side,
            quantity=r.quantity,
            price=r.price,
            executed_at=r.executed_at,
            fee=r.fee,
            commission=r.commission,
            external_id=r.external_id,
            dedupe_hash=r.dedupe_hash,
            is_unrecognized_symbol=r.is_unrecognized_symbol,
            is_duplicate=r.is_duplicate,
        )
        for r in payload.rows
    ]
    result = pipeline.commit_import(db, payload.account_id, payload.source, payload.filename, rows)
    daily_stat_sync.refresh_daily_stat(db, payload.account_id)
    db.commit()
    return result
