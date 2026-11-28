"""Who is asking: the viewer role for a request.

Two modes, chosen by PRECEDENT_AUTH:

- `demo` (default): the caller states its role (`role` parameter). Used by the demo UI. This is
  NOT access control against a malicious caller; it shows what each role would see.
- `token`: the role comes only from a signed JWT (HS256) in `Authorization: Bearer <token>`,
  issued by `precedent token issue`. A `role` parameter, if sent, must match the token.
  Missing, expired, tampered or unsigned tokens are rejected.

In production the token would come from the organization's identity provider; the API only
needs to verify it.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta

import jwt

AUTH_MODE_ENV = "PRECEDENT_AUTH"
SECRET_ENV = "PRECEDENT_AUTH_SECRET"
ALGORITHM = "HS256"
MIN_SECRET_BYTES = 32


class AuthError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


def mode() -> str:
    value = os.environ.get(AUTH_MODE_ENV, "demo").strip().lower()
    if value not in {"demo", "token"}:
        raise AuthError(503, f"server misconfigured: {AUTH_MODE_ENV} must be 'demo' or 'token'")
    return value


def _secret() -> str:
    secret = os.environ.get(SECRET_ENV, "")
    if len(secret.encode()) < MIN_SECRET_BYTES:
        # Fail closed: never verify tokens with a missing or weak key.
        raise AuthError(503, f"server misconfigured: {SECRET_ENV} must be at least 32 bytes")
    return secret


def issue_token(role: str, subject: str, ttl: timedelta = timedelta(hours=8)) -> str:
    now = datetime.now(UTC)
    claims = {"sub": subject, "role": role, "iat": now, "exp": now + ttl}
    return jwt.encode(claims, _secret(), algorithm=ALGORITHM)


def verify(token: str) -> dict:
    try:
        return jwt.decode(
            token,
            _secret(),
            algorithms=[ALGORITHM],  # pinned: rejects "none" and algorithm-confusion tokens
            options={"require": ["exp", "sub", "role"]},
            leeway=5,
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthError(401, "token expired") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthError(401, "invalid token") from exc


def effective_role(claimed: str | None, authorization: str | None) -> str:
    """The role this request may act as."""
    if mode() == "demo":
        if not claimed:
            raise AuthError(422, "role is required")
        return claimed
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AuthError(401, "missing bearer token")
    role = str(verify(authorization[7:].strip())["role"])
    if claimed and claimed.strip().casefold() != role.casefold():
        raise AuthError(403, "requested role does not match your token")
    return role
