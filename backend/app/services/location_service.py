"""
Redis GEO-based rider location service.
Key schema:
  riders:geo        - GEOADD key for all online riders
  riders:last_seen  - sorted set: score = unix timestamp
  riders:online     - set of online rider IDs
"""
import time
from typing import Optional
import redis.asyncio as aioredis
from app.core.redis import get_redis
from app.core.config import settings

GEO_KEY = "riders:geo"
LAST_SEEN_KEY = "riders:last_seen"
ONLINE_KEY = "riders:online"
RIDER_LOC_PREFIX = "rider:loc:"


async def update_rider_location(rider_id: str, lat: float, lng: float) -> None:
    r = await get_redis()
    now = time.time()
    pipe = r.pipeline()
    # GEO (lng first per Redis convention)
    pipe.geoadd(GEO_KEY, [lng, lat, rider_id])
    # last seen
    pipe.zadd(LAST_SEEN_KEY, {rider_id: now})
    # mark online
    pipe.sadd(ONLINE_KEY, rider_id)
    # individual key for quick read
    pipe.hset(f"{RIDER_LOC_PREFIX}{rider_id}", mapping={"lat": lat, "lng": lng, "ts": now})
    await pipe.execute()


async def get_rider_location(rider_id: str) -> Optional[dict]:
    r = await get_redis()
    data = await r.hgetall(f"{RIDER_LOC_PREFIX}{rider_id}")
    if not data:
        return None
    last_seen = float(data.get("ts", 0))
    if time.time() - last_seen > settings.RIDER_OFFLINE_TIMEOUT_SECONDS:
        return None
    return {"lat": float(data["lat"]), "lng": float(data["lng"]), "ts": last_seen}


async def find_nearest_riders(lat: float, lng: float, radius_km: float, exclude_ids: list[str] = None) -> list[dict]:
    """Return list of {rider_id, distance_km} sorted by distance, excluding offline and excluded riders."""
    r = await get_redis()
    now = time.time()
    cutoff = now - settings.RIDER_OFFLINE_TIMEOUT_SECONDS

    # Get recently-seen rider IDs
    online_riders = set(await r.zrangebyscore(LAST_SEEN_KEY, cutoff, "+inf"))
    if not online_riders:
        return []

    # Try GEO radius search
    out = []
    try:
        results = await r.georadius(
            GEO_KEY, lng, lat, radius_km, unit="km",
            withcoord=False, withdist=True, sort="ASC", count=50
        )
        for item in results:
            rid = item[0]
            dist = float(item[1])
            if rid not in online_riders:
                continue
            if exclude_ids and rid in exclude_ids:
                continue
            out.append({"rider_id": rid, "distance_km": dist})
    except Exception:
        # Fallback for fakeredis / environments without GEORADIUS:
        # return all online riders with estimated distance
        from haversine import haversine, Unit
        for rid in online_riders:
            if exclude_ids and rid in exclude_ids:
                continue
            loc_data = await r.hgetall(f"{RIDER_LOC_PREFIX}{rid}")
            if not loc_data:
                continue
            try:
                rlat, rlng = float(loc_data["lat"]), float(loc_data["lng"])
                dist = haversine((lat, lng), (rlat, rlng), unit=Unit.KILOMETERS)
                if dist <= radius_km:
                    out.append({"rider_id": rid, "distance_km": round(dist, 3)})
            except Exception:
                continue
        out.sort(key=lambda x: x["distance_km"])

    return out


async def mark_rider_offline(rider_id: str) -> None:
    r = await get_redis()
    pipe = r.pipeline()
    pipe.srem(ONLINE_KEY, rider_id)
    pipe.zrem(LAST_SEEN_KEY, rider_id)
    await pipe.execute()


async def sweep_offline_riders() -> list[str]:
    """Remove riders who haven't pinged for RIDER_OFFLINE_TIMEOUT_SECONDS. Returns their IDs."""
    r = await get_redis()
    cutoff = time.time() - settings.RIDER_OFFLINE_TIMEOUT_SECONDS
    stale = await r.zrangebyscore(LAST_SEEN_KEY, "-inf", cutoff)
    if stale:
        pipe = r.pipeline()
        for rid in stale:
            pipe.srem(ONLINE_KEY, rid)
        pipe.zremrangebyscore(LAST_SEEN_KEY, "-inf", cutoff)
        await pipe.execute()
    return stale


async def is_rider_online(rider_id: str) -> bool:
    r = await get_redis()
    score = await r.zscore(LAST_SEEN_KEY, rider_id)
    if score is None:
        return False
    return (time.time() - float(score)) <= settings.RIDER_OFFLINE_TIMEOUT_SECONDS
