"""Screenshot upload via presigned URLs — PRD §5.1, §8.

"Upload direct to S3 via presigned URL" — the Lambda never touches the file
bytes (sidesteps the 6MB payload limit entirely, PRD §8). Key generation and
URL signing are plain functions taking an injected boto3 client, so they're
testable without any network call: `generate_presigned_url` is a pure local
SigV4 computation, not an API request, so a client configured with fake
credentials and no real endpoint still produces a valid-shaped URL offline.

Read access currently goes through presigned S3 GET URLs rather than
CloudFront signed URLs — the production architecture in PRD §8 serves
screenshots via CloudFront, but that's a deployment-time swap (point the
frontend at CloudFront-signed URLs instead) that doesn't change this
module's contract, so it's deferred rather than built against
infrastructure that doesn't exist in local dev.
"""

from __future__ import annotations

import logging
import uuid

from botocore.client import BaseClient

logger = logging.getLogger(__name__)

PUT_URL_EXPIRY_SECONDS = 300  # long enough for a slow upload, short enough not to linger
GET_URL_EXPIRY_SECONDS = 3600

ALLOWED_CONTENT_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}


def generate_screenshot_key(account_id: int, trade_id: int, filename: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "png"
    return f"accounts/{account_id}/trades/{trade_id}/{uuid.uuid4().hex}.{ext}"


def create_presigned_put_url(s3_client: BaseClient, bucket: str, key: str, content_type: str) -> str:
    return s3_client.generate_presigned_url(
        "put_object",
        Params={"Bucket": bucket, "Key": key, "ContentType": content_type},
        ExpiresIn=PUT_URL_EXPIRY_SECONDS,
    )


def create_presigned_get_url(s3_client: BaseClient, bucket: str, key: str) -> str:
    return s3_client.generate_presigned_url(
        "get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=GET_URL_EXPIRY_SECONDS
    )


def delete_object(s3_client: BaseClient, bucket: str, key: str) -> None:
    """Best-effort — an attachment row deletion should not fail because the
    underlying object was already gone or the bucket is briefly unreachable."""
    try:
        s3_client.delete_object(Bucket=bucket, Key=key)
    except Exception:
        logger.warning("failed to delete s3 object %s/%s", bucket, key, exc_info=True)
