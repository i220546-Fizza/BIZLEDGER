"""Password hashing, access tokens and random tokens."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import Settings

ALGORITHM = "HS256"
_hasher = PasswordHasher()
# Checked when an account does not exist, so that the answer takes equally long.
_UNUSABLE_HASH = _hasher.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        _hasher.verify(password_hash or _UNUSABLE_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None


# 32 characters without 0, 1, I and O, which are easily confused on paper.
_CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def new_recovery_code() -> str:
    """100 random bits, in groups that a person can write down."""
    return "-".join("".join(secrets.choice(_CODE_ALPHABET) for _ in range(5)) for _ in range(4))


def hash_recovery_code(code: str) -> str:
    """Case, spaces and dashes do not matter when the code is typed in."""
    return hash_token("".join(char for char in code.upper() if char.isalnum()))


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    # These tokens are long and random, so a fast hash is enough.
    return hashlib.sha256(token.encode()).hexdigest()


def create_access_token(settings: Settings, user_id: uuid.UUID, session_id: uuid.UUID) -> str:
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "sid": str(session_id),
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm=ALGORITHM)


def read_access_token(settings: Settings, token: str) -> tuple[uuid.UUID, uuid.UUID] | None:
    """Return (user id, session id), or None when the token is not valid."""
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[ALGORITHM],
            options={"require": ["sub", "sid", "exp", "iat"]},
        )
        if claims.get("type") != "access":
            return None
        return uuid.UUID(claims["sub"]), uuid.UUID(claims["sid"])
    except (jwt.InvalidTokenError, ValueError):
        return None
