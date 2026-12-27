"""
Rate limiting via SlowAPI (wraps limits library with Redis backend).
Per-IP: 300 req/min on most endpoints.
Exempt paths: /api/eval/*, /api/riders/*/location, /api/payments/webhook
(these are called by simulators and test hooks at high frequency).
"""
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi import Request

# Use in-memory storage in dev, Redis in prod
def _get_limiter(redis_url: str | None = None):
    if redis_url and not redis_url.startswith("fakeredis"):
        try:
            storage_uri = redis_url.replace("redis://", "redis://")
            return Limiter(key_func=get_remote_address, storage_uri=storage_uri)
        except Exception:
            pass
    return Limiter(key_func=get_remote_address)


def should_skip_limit(request: Request) -> bool:
    """Return True for paths that must never be rate-limited."""
    path = request.url.path
    skip_prefixes = [
        "/api/eval/",
        "/health",
        "/docs",
        "/openapi.json",
        "/redoc",
    ]
    skip_exact_patterns = [
        "/location",       # rider location pings
        "/webhook",        # payment webhook from provider
    ]
    for prefix in skip_prefixes:
        if path.startswith(prefix):
            return True
    for pattern in skip_exact_patterns:
        if path.endswith(pattern):
            return True
    return False


limiter: Limiter | None = None


def get_limiter() -> Limiter:
    global limiter
    if limiter is None:
        from app.core.config import settings
        limiter = _get_limiter(settings.REDIS_URL)
    return limiter
