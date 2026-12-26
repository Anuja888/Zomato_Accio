import hashlib
import hmac
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "type": "refresh"})
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])


def verify_webhook_signature(raw_body: bytes, signature_header: str, secret: str) -> tuple[bool, str]:
    """
    Verify X-Signature: t=<unix_seconds>,v1=<hex HMAC-SHA256(secret, "<t>.<raw_body)")>
    Returns (valid: bool, reason: str)
    """
    try:
        parts = dict(item.split("=", 1) for item in signature_header.split(","))
        t = parts.get("t", "")
        v1 = parts.get("v1", "")
        if not t or not v1:
            return False, "malformed_signature"

        timestamp = int(t)
        now = int(time.time())
        if abs(now - timestamp) > 300:
            return False, "timestamp_too_old"

        payload = f"{t}.".encode() + raw_body
        expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()  # type: ignore
        if not hmac.compare_digest(expected, v1):
            return False, "invalid_signature"

        return True, "ok"
    except Exception as e:
        return False, str(e)
