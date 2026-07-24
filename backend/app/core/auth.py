"""Cognito JWT verification — PRD §8.

"'Single user, no auth' is fine locally, but this will be on the public
internet with your complete P&L history on it... JWT verified in a FastAPI
dependency." This is a gate, not per-user data scoping — the app is still
single-user (PRD non-goals), so a verified request just proves it came from
the one Cognito user, it doesn't change which rows get queried.

Off by default (`settings.auth_enabled = False`) so local dev and the test
suite never need a real Cognito pool; the deployed Lambda sets
`AUTH_ENABLED=true` plus the pool/client IDs via CDK (infra/stacks/compute_stack.py).
"""

from __future__ import annotations

import time
from functools import lru_cache

import jwt
from fastapi import HTTPException, Request
from jwt import PyJWKClient

from app.core.config import settings
from app.models.base import DEFAULT_USER_ID


class AuthError(HTTPException):
    def __init__(self, detail: str) -> None:
        super().__init__(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})


@lru_cache
def _jwks_client() -> PyJWKClient:
    if not settings.cognito_user_pool_id:
        raise AuthError("auth is enabled but cognito_user_pool_id is not configured")
    issuer = f"https://cognito-idp.{settings.cognito_region}.amazonaws.com/{settings.cognito_user_pool_id}"
    return PyJWKClient(f"{issuer}/.well-known/jwks.json", cache_keys=True)


def _issuer() -> str:
    return f"https://cognito-idp.{settings.cognito_region}.amazonaws.com/{settings.cognito_user_pool_id}"


def verify_cognito_token(token: str) -> dict:
    """Verifies signature, issuer, expiry, and audience/client id. Accepts
    both access and id tokens (Cognito access tokens carry `client_id`
    instead of `aud`, id tokens carry `aud` — check whichever is present)."""
    try:
        signing_key = _jwks_client().get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token, signing_key.key, algorithms=["RS256"], issuer=_issuer(),
            options={"verify_aud": False},  # checked manually below — differs by token type
        )
    except jwt.PyJWTError as exc:
        raise AuthError(f"invalid token: {exc}") from None

    if claims.get("token_use") not in ("access", "id"):
        raise AuthError("token is not an access or id token")

    audience_claim = claims.get("aud") or claims.get("client_id")
    if settings.cognito_app_client_id and audience_claim != settings.cognito_app_client_id:
        raise AuthError("token was not issued for this app client")

    if claims.get("exp", 0) < time.time():
        raise AuthError("token has expired")

    return claims


def get_current_user_id(request: Request) -> str:
    if not settings.auth_enabled:
        return DEFAULT_USER_ID

    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise AuthError("missing bearer token")

    claims = verify_cognito_token(auth_header.removeprefix("Bearer "))
    return claims["sub"]
