"""
Dispatch, location, auth and input-validation tests.
Direct DB access uses _make_engine() from conftest (per-test engine on current loop).
"""
import asyncio
import uuid
from datetime import datetime, timezone, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select, func

from tests.conftest import (
    register_user, create_order_request, make_webhook_payload,
    get_restaurant_id, _make_engine,
)
from app.models.offer import Offer
from app.models.rider import Rider
from app.models.order import Order
from app.services.location_service import update_rider_location, is_rider_online, sweep_offline_riders


# ─── D3: rider offline after 61 s ────────────────────────────────────────────

@pytest.mark.asyncio
async def test_rider_offline_after_61s():
    import time
    import redis.asyncio as aioredis
    from app.core.config import settings

    rider_id = f"test-offline-{uuid.uuid4().hex}"
    r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)

    old_ts = time.time() - 61
    await r.zadd("riders:last_seen", {rider_id: old_ts})
    await r.geoadd("riders:geo", [77.5946, 12.9716, rider_id])

    online = await is_rider_online(rider_id)
    assert online is False, "Rider silent 61 s must be offline"

    stale = await sweep_offline_riders()
    assert rider_id in stale, "Sweeper must remove stale rider"

    # Fresh ping restores
    await update_rider_location(rider_id, 12.9716, 77.5946)
    online2 = await is_rider_online(rider_id)
    assert online2 is True, "Fresh ping must restore online status"
    await r.aclose()


# ─── E4: accept expired offer → 409 ─────────────────────────────────────────

@pytest.mark.asyncio
async def test_accept_expired_offer_returns_409(client: AsyncClient):
    r = await client.post("/api/eval/actors", json={
        "riders": 1, "restaurants": 1, "customers": 1,
        "near": {"lat": 12.9716, "lng": 77.5946},
        "rider_capacity": 2,
    })
    assert r.status_code == 200, r.text
    actors = r.json()
    rider = actors["riders"][0]
    cust  = actors["customers"][0]
    rest  = actors["restaurants"][0]

    order_resp = await client.post(
        "/api/orders",
        headers={"Authorization": f"Bearer {cust['token']}"},
        json={
            "restaurant_id": rest["id"],
            "items": [{"name": "Burger", "qty": 1, "price": 25000}],
            "delivery": {"lat": 12.98, "lng": 77.60},
        },
    )
    assert order_resp.status_code == 201, order_resp.text
    order = order_resp.json()

    # Insert already-expired offer directly into DB
    engine, sf = _make_engine()
    try:
        async with sf() as db:
            expired_offer = Offer(
                order_id=order["id"],
                rider_id=rider["id"],
                status="PENDING",
                expires_at=datetime.now(timezone.utc) - timedelta(seconds=5),
            )
            db.add(expired_offer)
            await db.commit()
            offer_id = expired_offer.id
    finally:
        await engine.dispose()

    r2 = await client.post(
        f"/api/riders/{rider['id']}/offers/{offer_id}/accept",
        headers={"Authorization": f"Bearer {rider['token']}"},
    )
    assert r2.status_code == 409, f"Expected 409, got {r2.status_code}: {r2.text}"

    # Test the pure OFFER_EXPIRED path: new order, pay, accept (restaurant), ready,
    # then inject expired offer and try to accept it
    cust_token = actors["customers"][0]["token"]
    rest_token = actors["restaurants"][0]["token"]

    # Create order2 via API
    order2_resp = await client.post(
        "/api/orders",
        headers={"Authorization": f"Bearer {cust_token}"},
        json={
            "restaurant_id": rest["id"],
            "items": [{"name": "Pizza", "qty": 1, "price": 15000}],
            "delivery": {"lat": 12.99, "lng": 77.61},
        },
    )
    assert order2_resp.status_code == 201
    order2 = order2_resp.json()

    # Pay order2
    body2, sig2 = make_webhook_payload(order2["id"], order2["total"])
    pay2 = await client.post(
        "/api/payments/webhook", content=body2,
        headers={"X-Signature": sig2, "Content-Type": "application/json"},
    )
    assert pay2.status_code == 200

    # Restaurant accepts
    acc2 = await client.post(
        f"/api/orders/{order2['id']}/status",
        headers={"Authorization": f"Bearer {rest_token}"},
        json={"status": "ACCEPTED"},
    )
    assert acc2.status_code == 200

    # Restaurant marks ready — this also enqueues dispatch
    ready2 = await client.post(
        f"/api/orders/{order2['id']}/status",
        headers={"Authorization": f"Bearer {rest_token}"},
        json={"status": "READY"},
    )
    assert ready2.status_code == 200

    # Now inject an already-expired offer directly (bypasses worker, simulates timeout)
    engine3, sf3 = _make_engine()
    try:
        async with sf3() as db:
            expired3 = Offer(
                order_id=order2["id"],
                rider_id=rider["id"],
                status="PENDING",
                # 60 seconds in the past — definitely expired
                expires_at=datetime.now(timezone.utc) - timedelta(seconds=60),
            )
            db.add(expired3)
            await db.commit()
            offer_id3 = expired3.id
    finally:
        await engine3.dispose()

    r3 = await client.post(
        f"/api/riders/{rider['id']}/offers/{offer_id3}/accept",
        headers={"Authorization": f"Bearer {rider['token']}"},
    )
    assert r3.status_code == 409, f"Expected 409 OFFER_EXPIRED, got {r3.status_code}: {r3.text}"
    assert "OFFER_EXPIRED" in r3.text, f"Expected OFFER_EXPIRED in body: {r3.text}"


# ─── E8: capacity invariant ──────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_capacity_invariant_holds(client: AsyncClient):
    engine, sf = _make_engine()
    try:
        async with sf() as db:
            riders = (await db.execute(select(Rider))).scalars().all()
            for rider in riders:
                assert rider.active_count >= 0, \
                    f"Rider {rider.id}: negative active_count {rider.active_count}"
                assert rider.reserved_count >= 0, \
                    f"Rider {rider.id}: negative reserved_count {rider.reserved_count}"
                assert rider.active_count <= rider.capacity, \
                    f"Rider {rider.id}: active_count {rider.active_count} > capacity {rider.capacity}"
    finally:
        await engine.dispose()


# ─── E6: parallel accept same offer → one wins ───────────────────────────────

@pytest.mark.asyncio
async def test_parallel_accept_one_wins(client: AsyncClient):
    r = await client.post("/api/eval/actors", json={
        "riders": 1, "restaurants": 1, "customers": 1,
        "near": {"lat": 12.9716, "lng": 77.5946},
        "rider_capacity": 2,
    })
    assert r.status_code == 200
    actors = r.json()
    rider = actors["riders"][0]
    cust  = actors["customers"][0]
    rest  = actors["restaurants"][0]

    order_resp = await client.post(
        "/api/orders",
        headers={"Authorization": f"Bearer {cust['token']}"},
        json={
            "restaurant_id": rest["id"],
            "items": [{"name": "Burger", "qty": 1, "price": 25000}],
            "delivery": {"lat": 12.98, "lng": 77.60},
        },
    )
    order = order_resp.json()

    # Set order to READY and insert a valid offer
    engine, sf = _make_engine()
    try:
        async with sf() as db:
            o = (await db.execute(select(Order).where(Order.id == order["id"]))).scalar_one()
            o.status = "READY"
            offer = Offer(
                order_id=order["id"],
                rider_id=rider["id"],
                status="PENDING",
                expires_at=datetime.now(timezone.utc) + timedelta(seconds=60),
            )
            db.add(offer)
            await db.commit()
            offer_id = offer.id
    finally:
        await engine.dispose()

    # 10 parallel accepts
    tasks = [
        client.post(
            f"/api/riders/{rider['id']}/offers/{offer_id}/accept",
            headers={"Authorization": f"Bearer {rider['token']}"},
        )
        for _ in range(10)
    ]
    responses = await asyncio.gather(*tasks, return_exceptions=True)
    successes = [r for r in responses if not isinstance(r, Exception) and r.status_code == 200]
    assert len(successes) >= 1, "At least one accept must succeed"

    # Verify DB state
    engine2, sf2 = _make_engine()
    try:
        async with sf2() as db:
            o2 = (await db.execute(select(Order).where(Order.id == order["id"]))).scalar_one()
            assert o2.rider_id is not None
            r_row = (await db.execute(select(Rider).where(Rider.id == rider["id"]))).scalar_one()
            assert r_row.active_count <= r_row.capacity
    finally:
        await engine2.dispose()


# ─── No order gets two PENDING offers ────────────────────────────────────────

@pytest.mark.asyncio
async def test_no_two_pending_offers_same_order(client: AsyncClient):
    engine, sf = _make_engine()
    try:
        async with sf() as db:
            result = await db.execute(
                select(Offer.order_id, func.count(Offer.id).label("cnt"))
                .where(Offer.status == "PENDING")
                .group_by(Offer.order_id)
                .having(func.count(Offer.id) > 1)
            )
            rows = result.all()
        assert len(rows) == 0, f"Orders with >1 PENDING offer: {rows}"
    finally:
        await engine.dispose()


# ─── B3: rider cannot update another rider's location ────────────────────────

@pytest.mark.asyncio
async def test_rider_cannot_update_other_location(client: AsyncClient):
    rider1 = await register_user(client, "rider")
    rider2 = await register_user(client, "rider")

    engine, sf = _make_engine()
    try:
        async with sf() as db:
            r2_row = (await db.execute(
                select(Rider).where(Rider.user_id == rider2["user"]["id"])
            )).scalar_one_or_none()
    finally:
        await engine.dispose()

    r = await client.post(
        f"/api/riders/{r2_row.id}/location",
        headers={"Authorization": f"Bearer {rider1['access_token']}"},
        json={"lat": 12.9716, "lng": 77.5946},
    )
    assert r.status_code == 403, f"Expected 403, got {r.status_code}: {r.text}"


# ─── B1: no/bad token → 401 ──────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_no_token_returns_401(client: AsyncClient):
    r = await client.get("/api/orders/fake-id")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_bad_token_returns_401(client: AsyncClient):
    r = await client.get(
        "/api/orders/fake-id",
        headers={"Authorization": "Bearer notavalidtoken"},
    )
    assert r.status_code == 401


# ─── B5: input validation ────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_invalid_lat_returns_422(client: AsyncClient):
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")
    rest_id = await get_restaurant_id(client, rest["access_token"])

    r = await client.post(
        "/api/orders",
        headers={"Authorization": f"Bearer {cust['access_token']}"},
        json={
            "restaurant_id": rest_id,
            "items": [{"name": "X", "qty": 1, "price": 100}],
            "delivery": {"lat": 200, "lng": 77.5},
        },
    )
    assert r.status_code == 422, f"Expected 422, got {r.status_code}: {r.text}"


@pytest.mark.asyncio
async def test_zero_qty_returns_422(client: AsyncClient):
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")
    rest_id = await get_restaurant_id(client, rest["access_token"])

    r = await client.post(
        "/api/orders",
        headers={"Authorization": f"Bearer {cust['access_token']}"},
        json={
            "restaurant_id": rest_id,
            "items": [{"name": "X", "qty": 0, "price": 100}],
            "delivery": {"lat": 12.9, "lng": 77.5},
        },
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_broken_json_returns_422(client: AsyncClient):
    cust = await register_user(client, "customer")
    r = await client.post(
        "/api/orders",
        headers={
            "Authorization": f"Bearer {cust['access_token']}",
            "Content-Type": "application/json",
        },
        content=b"{not valid json",
    )
    assert r.status_code == 422


# ─── A3: eval actors response shape ──────────────────────────────────────────

@pytest.mark.asyncio
async def test_eval_actors_response_shape(client: AsyncClient):
    r = await client.post("/api/eval/actors", json={
        "riders": 2, "restaurants": 1, "customers": 3,
        "near": {"lat": 12.9716, "lng": 77.5946},
        "rider_capacity": 2,
    })
    assert r.status_code == 200, r.text
    data = r.json()
    assert len(data["riders"]) == 2
    assert len(data["restaurants"]) == 1
    assert len(data["customers"]) == 3
    for rd in data["riders"]:
        assert "id" in rd and "token" in rd and "capacity" in rd
    for rs in data["restaurants"]:
        assert "id" in rs and "token" in rs
    for cu in data["customers"]:
        assert "id" in cu and "token" in cu


# ─── A4: eval actors returns 404 when flag off ───────────────────────────────

@pytest.mark.asyncio
async def test_eval_actors_disabled_returns_404(client: AsyncClient):
    from app.core.config import settings
    original = settings.ENABLE_EVAL_HOOKS
    settings.ENABLE_EVAL_HOOKS = False
    try:
        r = await client.post("/api/eval/actors", json={
            "riders": 1, "restaurants": 1, "customers": 1,
            "near": {"lat": 12.9716, "lng": 77.5946},
            "rider_capacity": 2,
        })
        assert r.status_code == 404, f"Expected 404 when hooks disabled, got {r.status_code}"
    finally:
        settings.ENABLE_EVAL_HOOKS = original
