import base64
import hashlib
import hmac
import secrets
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

_ph = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _ph.check_needs_rehash(password_hash)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_secure_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def _get_fernet() -> Fernet:
    settings = get_settings()
    key = settings.STORAGE_ENCRYPTION_KEY
    # Ensure valid 32-byte url-safe base64 key
    try:
        return Fernet(key.encode("utf-8"))
    except Exception:
        derived = base64.urlsafe_b64encode(hashlib.sha256(key.encode("utf-8")).digest())
        return Fernet(derived)


def encrypt_bytes(data: bytes) -> bytes:
    return _get_fernet().encrypt(data)


def decrypt_bytes(token: bytes) -> bytes:
    try:
        return _get_fernet().decrypt(token)
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt protected payload.") from exc


def encrypt_text(plaintext: str) -> str:
    return encrypt_bytes(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_text(ciphertext: str) -> str:
    return decrypt_bytes(ciphertext.encode("utf-8")).decode("utf-8")


def compute_record_signature(payload: dict[str, Any]) -> str:
    settings = get_settings()
    serialized = repr(sorted(payload.items())).encode("utf-8")
    return hmac.new(
        settings.JWT_SECRET_KEY.encode("utf-8"),
        serialized,
        hashlib.sha256,
    ).hexdigest()


def sign_download_url(document_id: str, user_id: str, expires_ts: int) -> str:
    settings = get_settings()
    msg = f"{document_id}:{user_id}:{expires_ts}".encode("utf-8")
    return hmac.new(
        settings.DOCUMENT_URL_SIGNING_KEY.encode("utf-8"),
        msg,
        hashlib.sha256,
    ).hexdigest()


def verify_download_signature(document_id: str, user_id: str, expires_ts: int, signature: str) -> bool:
    expected = sign_download_url(document_id, user_id, expires_ts)
    return hmac.compare_digest(expected, signature)

