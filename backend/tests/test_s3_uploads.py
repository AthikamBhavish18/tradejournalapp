from app.core.aws import get_s3_client
from app.core.config import settings
from app.services.s3_uploads import (
    create_presigned_get_url,
    create_presigned_put_url,
    generate_screenshot_key,
)


def test_generate_screenshot_key_is_namespaced_and_unique():
    key1 = generate_screenshot_key(account_id=1, trade_id=2, filename="chart.png")
    key2 = generate_screenshot_key(account_id=1, trade_id=2, filename="chart.png")
    assert key1.startswith("accounts/1/trades/2/")
    assert key1.endswith(".png")
    assert key1 != key2  # never collide across two pastes of the same filename


def test_generate_screenshot_key_defaults_extension_when_filename_has_none():
    key = generate_screenshot_key(account_id=1, trade_id=2, filename="clipboard-image")
    assert key.endswith(".png")


def test_presigned_put_url_is_signed_for_the_given_bucket_and_key():
    client = get_s3_client()
    key = generate_screenshot_key(1, 2, "chart.png")
    url = create_presigned_put_url(client, "test-bucket", key, "image/png")
    assert "test-bucket" in url
    assert key in url
    assert "X-Amz-Signature" in url  # actually SigV4-signed, not a bare URL


def test_presigned_get_url_is_signed_for_the_given_bucket_and_key():
    client = get_s3_client()
    key = generate_screenshot_key(1, 2, "chart.png")
    url = create_presigned_get_url(client, "test-bucket", key)
    assert "test-bucket" in url
    assert key in url
    assert "X-Amz-Signature" in url


def test_presigned_urls_for_different_keys_never_collide():
    client = get_s3_client()
    url1 = create_presigned_put_url(client, "test-bucket", "a.png", "image/png")
    url2 = create_presigned_put_url(client, "test-bucket", "b.png", "image/png")
    assert url1 != url2


def test_get_s3_client_tolerates_empty_string_endpoint_url():
    """The deployed Lambda sets S3_ENDPOINT_URL="" (empty string, not
    unset) — botocore's create_endpoint() rejects "" outright with
    `ValueError: Invalid endpoint:`, which previously broke every
    presigned-upload request in production. get_s3_client must normalize
    a falsy endpoint_url to None before handing it to boto3."""
    original = settings.s3_endpoint_url
    settings.s3_endpoint_url = ""
    get_s3_client.cache_clear()
    try:
        client = get_s3_client()
        assert client.meta.endpoint_url.startswith("https://s3")
    finally:
        settings.s3_endpoint_url = original
        get_s3_client.cache_clear()
