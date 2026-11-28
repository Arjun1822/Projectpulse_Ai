"""Cryptographic password hashing, JWT issuance/verification, and token utilities."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from typing import Any
import uuid

import bcrypt
import jwt

from app.core.config import settings


def utc_now() -> datetime:
    """Return timezone-aware current UTC timestamp."""
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Normalize naive datetimes (e.g. from MySQL/PyMySQL) to UTC-aware datetimes."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify plaintext password against stored bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def hash_token(raw_token: str) -> str:
    """Return deterministic SHA-256 hex digest for storing refresh/reset tokens safely."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_opaque_token() -> str:
    """Generate a URL-safe random token for password resets."""
    return secrets.token_urlsafe(32)


def create_access_token(
    *,
    subject_user_id: str,
    email: str,
    is_platform_admin: bool = False,
    expires_delta: timedelta | None = None,
) -> str:
    """Issue a signed JWT access token."""
    now = utc_now()
    exp = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload = {
        "sub": subject_user_id,
        "email": email,
        "is_platform_admin": is_platform_admin,
        "type": "access",
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(
    *,
    subject_user_id: str,
    expires_delta: timedelta | None = None,
) -> tuple[str, str, datetime]:
    """Issue a signed JWT refresh token returning (raw_token, jti, expires_at_utc)."""
    now = utc_now()
    exp = now + (expires_delta or timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS))
    jti = uuid.uuid4().hex
    payload = {
        "sub": subject_user_id,
        "type": "refresh",
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    raw_token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return raw_token, jti, exp


def decode_jwt_token(token: str, *, expected_type: str) -> dict[str, Any]:
    """Decode and validate a JWT token, enforcing signature, expiration, and token type."""
    payload = jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
    )
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError(f"Expected token type '{expected_type}'")
    if not payload.get("sub"):
        raise jwt.InvalidTokenError("Missing subject claim")
    return payload
