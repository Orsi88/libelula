"""Passwords, tokens and lockout (RN-AUTH-*, RNF-SEC-04). Pure functions: no database here."""
import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.config import settings

ACCESS_TTL = timedelta(minutes=30)
REFRESH_TTL = timedelta(days=7)
MAX_FAILURES = 5  # RN-AUTH-05
LOCK_TIME = timedelta(minutes=15)

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def create_access_token(user_id: uuid.UUID, now: datetime | None = None) -> str:
    now = now or datetime.now(UTC)
    return jwt.encode({"sub": str(user_id), "type": "access", "iat": now, "exp": now + ACCESS_TTL},
                      settings().jwt_secret, algorithm="HS256")


def read_access_token(token: str) -> uuid.UUID | None:
    """User id of a valid, unexpired access token; None for anything else."""
    try:
        claims = jwt.decode(token, settings().jwt_secret, algorithms=["HS256"])
        return uuid.UUID(claims["sub"]) if claims.get("type") == "access" else None
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


def new_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    """Refresh tokens are stored only as this hash."""
    return hashlib.sha256(token.encode()).hexdigest()


def temporary_password() -> str:
    return secrets.token_urlsafe(9)


def after_failure(failed_count: int, now: datetime) -> tuple[int, datetime | None]:
    """(new failure count, locked_until). The 5th consecutive failure locks for 15 min and restarts the count."""
    failed_count += 1
    if failed_count >= MAX_FAILURES:
        return 0, now + LOCK_TIME
    return failed_count, None


def is_locked(locked_until: datetime | None, now: datetime) -> bool:
    return locked_until is not None and locked_until > now
