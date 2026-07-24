from pydantic import BaseModel

from app.models.enums import AttachmentKind


class PresignUploadRequest(BaseModel):
    filename: str
    content_type: str
    kind: AttachmentKind


class PresignUploadResponse(BaseModel):
    upload_url: str
    s3_key: str


class AttachmentCreate(BaseModel):
    s3_key: str
    kind: AttachmentKind
    caption: str | None = None
    sort_order: int = 0


class AttachmentRead(BaseModel):
    """Not built via from_attributes — `view_url` is a freshly-signed
    per-request URL, not a stored column (PRD §8: presigned GET URLs expire,
    so this must be regenerated on every read, never cached in the DB)."""

    id: int
    trade_id: int
    kind: AttachmentKind
    caption: str | None
    sort_order: int
    view_url: str
