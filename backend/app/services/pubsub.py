"""Redis pub/sub for SSE events."""
import json
import asyncio
from app.core.redis import get_redis

CHANNEL_PREFIX = "order:events:"


async def publish_order_event(order_id: str, event: dict) -> None:
    r = await get_redis()
    channel = f"{CHANNEL_PREFIX}{order_id}"
    await r.publish(channel, json.dumps(event))


async def subscribe_order_events(order_id: str):
    """Async generator yielding events for the given order."""
    import redis.asyncio as aioredis
    from app.core.config import settings
    r = aioredis.from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True)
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
