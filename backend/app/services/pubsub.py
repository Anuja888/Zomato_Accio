"""Redis pub/sub for SSE events."""
import asyncio
import json
from typing import AsyncGenerator

from app.core.config import settings

CHANNEL_PREFIX = "order:events:"


async def publish_order_event(order_id: str, event: dict) -> None:
    from app.core.redis import get_redis
    r = await get_redis()
    channel = f"{CHANNEL_PREFIX}{order_id}"
    await r.publish(channel, json.dumps(event))


async def subscribe_order_events(order_id: str) -> AsyncGenerator[dict, None]:
    """Async generator yielding events for the given order."""
    import redis.asyncio as aioredis
    url = settings.REDIS_URL
    kwargs = {"encoding": "utf-8", "decode_responses": True}
    if url.startswith("rediss://"):
        kwargs["ssl_cert_reqs"] = None
    r = aioredis.from_url(url, **kwargs)
    pubsub = r.pubsub()
    channel = f"{CHANNEL_PREFIX}{order_id}"
    await pubsub.subscribe(channel)
    try:
        async for message in pubsub.listen():
            if message["type"] == "message":
                try:
                    yield json.loads(message["data"])
                except Exception:
                    pass
    finally:
        await pubsub.unsubscribe(channel)
        await r.aclose()
