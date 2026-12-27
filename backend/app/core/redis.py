import redis.asyncio as aioredis
from app.core.config import settings

_redis_pool: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    global _redis_pool
    if _redis_pool is None:
        url = settings.REDIS_URL
        # Only pass ssl_cert_reqs for rediss:// (TLS) URLs — not plain redis://
        if url.startswith("rediss://"):
            _redis_pool = aioredis.from_url(
                url,
                encoding="utf-8",
                decode_responses=True,
                max_connections=100,
                ssl_cert_reqs=None,
            )
        else:
            _redis_pool = aioredis.from_url(
                url,
                encoding="utf-8",
                decode_responses=True,
                max_connections=100,
            )
    return _redis_pool


async def close_redis():
    global _redis_pool
    if _redis_pool:
        try:
            await _redis_pool.aclose()
        except Exception:
            pass
        _redis_pool = None
