import redis.asyncio as aioredis
from app.core.config import settings

_redis_pool: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    global _redis_pool
    if _redis_pool is None:
        redis_url = settings.REDIS_URL
        # Render provides rediss:// (TLS) — redis-py supports it natively
        _redis_pool = aioredis.from_url(
            redis_url,
            encoding="utf-8",
            decode_responses=True,
            max_connections=100,
            ssl_cert_reqs=None,  # Render Redis uses self-signed cert
        )
    return _redis_pool


async def close_redis():
    global _redis_pool
    if _redis_pool:
        await _redis_pool.aclose()
        _redis_pool = None
