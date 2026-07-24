from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.aws import get_s3_client
from app.core.config import settings
from app.core.db import get_db
from app.models.attachment import Attachment
from app.models.trade import Trade
from app.schemas.attachment import AttachmentCreate, AttachmentRead, PresignUploadRequest, PresignUploadResponse
from app.services.s3_uploads import (
    ALLOWED_CONTENT_TYPES,
    create_presigned_get_url,
    create_presigned_put_url,
    delete_object,
    generate_screenshot_key,
)

router = APIRouter(tags=["attachments"])


def _to_read(attachment: Attachment) -> AttachmentRead:
    view_url = create_presigned_get_url(get_s3_client(), settings.s3_bucket_screenshots, attachment.s3_key)
    return AttachmentRead(
        id=attachment.id, trade_id=attachment.trade_id, kind=attachment.kind,
        caption=attachment.caption, sort_order=attachment.sort_order, view_url=view_url,
    )


@router.post("/trades/{trade_id}/attachments/presign", response_model=PresignUploadResponse)
def presign_attachment_upload(trade_id: int, payload: PresignUploadRequest, db: Session = Depends(get_db)) -> PresignUploadResponse:
    """PRD §5.1 — "clipboard paste as the primary path... upload direct to S3
    via presigned URL." Issues a short-lived PUT URL; nothing is recorded in
    the DB until the client confirms the upload via POST .../attachments."""
    trade = db.get(Trade, trade_id)
    if trade is None:
        raise HTTPException(404, "trade not found")
    if payload.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(422, f"unsupported content type: {payload.content_type!r}")

    key = generate_screenshot_key(trade.account_id, trade_id, payload.filename)
    upload_url = create_presigned_put_url(get_s3_client(), settings.s3_bucket_screenshots, key, payload.content_type)
    return PresignUploadResponse(upload_url=upload_url, s3_key=key)


@router.post("/trades/{trade_id}/attachments", response_model=AttachmentRead, status_code=201)
def create_attachment(trade_id: int, payload: AttachmentCreate, db: Session = Depends(get_db)) -> AttachmentRead:
    trade = db.get(Trade, trade_id)
    if trade is None:
        raise HTTPException(404, "trade not found")
    attachment = Attachment(trade_id=trade_id, **payload.model_dump())
    db.add(attachment)
    db.commit()
    db.refresh(attachment)
    return _to_read(attachment)


@router.get("/trades/{trade_id}/attachments", response_model=list[AttachmentRead])
def list_attachments(trade_id: int, db: Session = Depends(get_db)) -> list[AttachmentRead]:
    if db.get(Trade, trade_id) is None:
        raise HTTPException(404, "trade not found")
    attachments = list(
        db.scalars(select(Attachment).where(Attachment.trade_id == trade_id).order_by(Attachment.sort_order))
    )
    return [_to_read(a) for a in attachments]


@router.delete("/attachments/{attachment_id}", status_code=204)
def delete_attachment(attachment_id: int, db: Session = Depends(get_db)) -> None:
    attachment = db.get(Attachment, attachment_id)
    if attachment is None:
        raise HTTPException(404, "attachment not found")
    delete_object(get_s3_client(), settings.s3_bucket_screenshots, attachment.s3_key)
    db.delete(attachment)
    db.commit()
