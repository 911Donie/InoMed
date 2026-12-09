from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import threading
import time
import uuid

import jwt
import pyotp

from app.core.config import get_settings


class LoginRateLimiter:
    """Thread-safe sliding window rate limiter for authentication endpoints."""

    def __init__(self) -> None:
        self._attempts: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check_and_record(self, key: str) -> tuple[bool, int]:
        settings = get_settings()
        window = settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS
        limit = settings.LOGIN_RATE_LIMIT_ATTEMPTS
        now = time.monotonic()

        with self._lock:
            q = self._attempts[key]
            while q and now - q[0] > window:
                q.popleft()
            if len(q) >= limit:
                retry_after = int(window - (now - q[0])) + 1
                return False, max(retry_after, 1)
            q.append(now)
            return True, 0

    def reset(self, key: str) -> None:
        with self._lock:
            self._attempts.pop(key, None)


login_rate_limiter = LoginRateLimiter()


def create_access_token(
    user_id: uuid.UUID,
    role: str,
    session_id: uuid.UUID,
    mfa_pending: bool = False,
    expires_delta: timedelta | None = None,
) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload = {
        "sub": str(user_id),
        "role": role,
        "sid": str(session_id),
        "mfa_pending": mfa_pending,
        "type": "mfa_challenge" if mfa_pending else "access",
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
        options={"require": ["exp", "sub", "role", "sid", "type"]},
    )


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def get_totp_provisioning_uri(secret: str, email: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name="UnifiedCare AI")


def verify_totp_code(secret: str, code: str) -> bool:
    totp = pyotp.TOTP(secret)
    return totp.verify(code.strip(), valid_window=1)

