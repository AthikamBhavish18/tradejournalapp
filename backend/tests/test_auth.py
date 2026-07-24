import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import Request

from app.core import auth as auth_module
from app.models.base import DEFAULT_USER_ID

USER_POOL_ID = "us-east-1_TestPool"
CLIENT_ID = "test-client-id"
REGION = "us-east-1"


@pytest.fixture()
def rsa_keypair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def _make_token(private_key, *, issuer, client_id=CLIENT_ID, token_use="access", exp_delta=3600, **extra_claims):
    now = int(time.time())
    claims = {
        "iss": issuer, "token_use": token_use, "client_id": client_id,
        "sub": "cognito-user-sub-123", "iat": now, "exp": now + exp_delta,
        **extra_claims,
    }
    return jwt.encode(claims, private_key, algorithm="RS256", headers={"kid": "test-key"})


def _patch_settings_for_auth(monkeypatch, *, enabled=True):
    monkeypatch.setattr(auth_module.settings, "auth_enabled", enabled)
    monkeypatch.setattr(auth_module.settings, "cognito_user_pool_id", USER_POOL_ID)
    monkeypatch.setattr(auth_module.settings, "cognito_app_client_id", CLIENT_ID)
    monkeypatch.setattr(auth_module.settings, "cognito_region", REGION)


def _patch_jwks(monkeypatch, public_key):
    fake_client = SimpleNamespace(get_signing_key_from_jwt=lambda token: SimpleNamespace(key=public_key))
    monkeypatch.setattr(auth_module, "_jwks_client", lambda: fake_client)


def _issuer():
    return f"https://cognito-idp.{REGION}.amazonaws.com/{USER_POOL_ID}"


def make_request(auth_header: str | None) -> Request:
    headers = [(b"authorization", auth_header.encode())] if auth_header else []
    scope = {"type": "http", "headers": headers, "method": "GET", "path": "/"}
    return Request(scope)


# ---------------------------------------------------------------------------
# get_current_user_id — disabled (local dev / test default)
# ---------------------------------------------------------------------------


def test_auth_disabled_returns_default_user_id_without_checking_anything():
    assert auth_module.settings.auth_enabled is False  # the actual default, not just this test's patch
    result = auth_module.get_current_user_id(make_request(None))
    assert result == DEFAULT_USER_ID


# ---------------------------------------------------------------------------
# verify_cognito_token — enabled
# ---------------------------------------------------------------------------


def test_valid_token_returns_claims(monkeypatch, rsa_keypair):
    private_key, public_key = rsa_keypair
    _patch_settings_for_auth(monkeypatch)
    _patch_jwks(monkeypatch, public_key)

    token = _make_token(private_key, issuer=_issuer())
    claims = auth_module.verify_cognito_token(token)
    assert claims["sub"] == "cognito-user-sub-123"


def test_id_token_is_also_accepted(monkeypatch, rsa_keypair):
    private_key, public_key = rsa_keypair
    _patch_settings_for_auth(monkeypatch)
    _patch_jwks(monkeypatch, public_key)

    token = _make_token(private_key, issuer=_issuer(), token_use="id", aud=CLIENT_ID)
    claims = auth_module.verify_cognito_token(token)
    assert claims["token_use"] == "id"


def test_expired_token_rejected(monkeypatch, rsa_keypair):
    private_key, public_key = rsa_keypair
    _patch_settings_for_auth(monkeypatch)
    _patch_jwks(monkeypatch, public_key)

    token = _make_token(private_key, issuer=_issuer(), exp_delta=-3600)
    with pytest.raises(auth_module.AuthError):
        auth_module.verify_cognito_token(token)


def test_wrong_issuer_rejected(monkeypatch, rsa_keypair):
    private_key, public_key = rsa_keypair
    _patch_settings_for_auth(monkeypatch)
    _patch_jwks(monkeypatch, public_key)

    token = _make_token(private_key, issuer="https://cognito-idp.us-east-1.amazonaws.com/us-east-1_SomeOtherPool")
    with pytest.raises(auth_module.AuthError):
        auth_module.verify_cognito_token(token)


def test_wrong_client_id_rejected(monkeypatch, rsa_keypair):
    private_key, public_key = rsa_keypair
    _patch_settings_for_auth(monkeypatch)
    _patch_jwks(monkeypatch, public_key)

    token = _make_token(private_key, issuer=_issuer(), client_id="a-different-client")
    with pytest.raises(auth_module.AuthError):
        auth_module.verify_cognito_token(token)


def test_signature_from_wrong_key_rejected(monkeypatch, rsa_keypair):
    _, public_key = rsa_keypair
    other_private_key, _ = (rsa.generate_private_key(public_exponent=65537, key_size=2048), None)
    _patch_settings_for_auth(monkeypatch)
    _patch_jwks(monkeypatch, public_key)  # JWKS says this key signs tokens...

    token = _make_token(other_private_key, issuer=_issuer())  # ...but this token was signed by a different key
    with pytest.raises(auth_module.AuthError):
        auth_module.verify_cognito_token(token)


def test_malformed_token_rejected(monkeypatch, rsa_keypair):
    _, public_key = rsa_keypair
    _patch_settings_for_auth(monkeypatch)
    _patch_jwks(monkeypatch, public_key)

    with pytest.raises(auth_module.AuthError):
        auth_module.verify_cognito_token("not-a-jwt-at-all")


def test_token_use_must_be_access_or_id(monkeypatch, rsa_keypair):
    private_key, public_key = rsa_keypair
    _patch_settings_for_auth(monkeypatch)
    _patch_jwks(monkeypatch, public_key)

    token = _make_token(private_key, issuer=_issuer(), token_use="refresh")
    with pytest.raises(auth_module.AuthError):
        auth_module.verify_cognito_token(token)


# ---------------------------------------------------------------------------
# get_current_user_id — enabled
# ---------------------------------------------------------------------------


def test_get_current_user_id_requires_bearer_header_when_enabled(monkeypatch, rsa_keypair):
    _, public_key = rsa_keypair
    _patch_settings_for_auth(monkeypatch)
    _patch_jwks(monkeypatch, public_key)

    with pytest.raises(auth_module.AuthError):
        auth_module.get_current_user_id(make_request(None))


def test_get_current_user_id_returns_sub_from_valid_token(monkeypatch, rsa_keypair):
    private_key, public_key = rsa_keypair
    _patch_settings_for_auth(monkeypatch)
    _patch_jwks(monkeypatch, public_key)

    token = _make_token(private_key, issuer=_issuer())
    result = auth_module.get_current_user_id(make_request(f"Bearer {token}"))
    assert result == "cognito-user-sub-123"
