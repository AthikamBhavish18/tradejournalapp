"""boto3 client factory — PRD §8.

`s3_endpoint_url` points at the local MinIO container in dev
(docker-compose.yml) and is unset in deployment, where boto3 falls back to
the real AWS S3 endpoint and picks up credentials from the Lambda
execution role rather than the static keys used locally.
"""

from __future__ import annotations

from functools import lru_cache

import boto3
from botocore.client import BaseClient
from botocore.config import Config

from app.core.config import settings


@lru_cache
def get_s3_client() -> BaseClient:
    # The deployed Lambda sets S3_ENDPOINT_URL="" (empty string), not unset —
    # botocore's create_endpoint() treats "" as a malformed override and
    # raises `ValueError: Invalid endpoint:` rather than falling back to the
    # real AWS endpoint, so falsy values are normalized to None here.
    endpoint_url = settings.s3_endpoint_url or None
    return boto3.client(
        "s3",
        region_name=settings.aws_region,
        endpoint_url=endpoint_url,
        aws_access_key_id=settings.s3_access_key_id if endpoint_url else None,
        aws_secret_access_key=settings.s3_secret_access_key if endpoint_url else None,
        # MinIO needs path-style addressing (bucket.localhost doesn't
        # resolve); real S3 is fine with either, so this is safe everywhere.
        # Short timeout + no retries: the only client-facing caller of a real
        # (non-presigned) network call is delete_object's best-effort cleanup
        # (services/s3_uploads.py) — it should fail fast, not make an
        # attachment deletion hang behind botocore's default backoff.
        config=Config(
            s3={"addressing_style": "path"},
            signature_version="s3v4",
            connect_timeout=2,
            read_timeout=3,
            retries={"max_attempts": 1},
        ),
    )
