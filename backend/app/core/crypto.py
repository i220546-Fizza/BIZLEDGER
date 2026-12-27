"""Encrypts the few secrets that have to be read back, such as mailbox passwords."""

import base64

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.core.config import get_settings


def can_encrypt() -> bool:
    return bool(get_settings().encryption_key.get_secret_value())


def encrypt(value: str) -> str:
    return _cipher().encrypt(value.encode()).decode()


def decrypt(value: str) -> str | None:
    """None when ENCRYPTION_KEY is missing or is not the one used to encrypt."""
    if not can_encrypt():
        return None
    try:
        return _cipher().decrypt(value.encode()).decode()
    except InvalidToken:
        return None


def _cipher() -> Fernet:
    secret = get_settings().encryption_key.get_secret_value().encode()
    key = HKDF(hashes.SHA256(), length=32, salt=None, info=b"bizledger mailbox password")
    return Fernet(base64.urlsafe_b64encode(key.derive(secret)))
