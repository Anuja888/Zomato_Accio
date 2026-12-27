"""
State machine, roles, ownership, and idempotency tests.
All tests use real PostgreSQL. No mocks, no monkeypatching of logic.
"""
import asyncio
import uuid
import pytest
from httpx import AsyncClient

from tests.conftest import (
    register_user, create_order_request, make_webhook_payload, get_restaurant_id
)


# ─── helpers ────────────────────────────────────────────────────────────────

async def pay_order(client: AsyncClient, order_id: str, total: int) -> None:
    body, sig = make_webhook_payload(order_id, total)
    r = await client.post(
        "/api/payments/webhook",
        content=body,
        headers={"X-Signature": sig, "Content-Type": "application/json"},
    )
    assert r.status_code == 200, f"payment failed: {r.text}"


async def advance_to_ready(client: AsyncClient, cust_token: str, rest_data: dict) -> dict:
    """Create order → pay → restaurant accept → restaurant ready. Returns order dict."""
    rest_token = rest_data["access_token"]
    restaurant_id = await get_restaurant_id(client, rest_token)

    resp = await create_order_request(client, cust_token, restaurant_id)
    assert resp.status_code == 201, resp.text
    order = resp.json()
    assert "id" in order and "status" in order and "total" in order

    await pay_order(client, order["id"], order["total"])

    r = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {rest_token}"},
        json={"status": "ACCEPTED"},
    )
    assert r.status_code == 200, f"accept failed: {r.text}"

    r2 = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {rest_token}"},
        json={"status": "READY"},
    )
    assert r2.status_code == 200, f"ready failed: {r2.text}"
    return r2.json()


# ─── A7: order JSON always has id, status, total ────────────────────────────

@pytest.mark.asyncio
async def test_order_response_shape(client: AsyncClient):
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")
    rest_id = await get_restaurant_id(client, rest["access_token"])

    resp = await create_order_request(client, cust["access_token"], rest_id)
    assert resp.status_code == 201
    body = resp.json()
    assert "id" in body,     f"missing id: {body}"
    assert "status" in body, f"missing status: {body}"
    assert "total" in body,  f"missing total: {body}"
    assert body["status"] == "PLACED"
    assert body["total"] == 25000


# ─── Full happy path ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_happy_path_placed_to_ready(client: AsyncClient):
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")
    order = await advance_to_ready(client, cust["access_token"], rest)
    assert order["status"] == "READY"


# ─── Illegal transitions return 409 ──────────────────────────────────────────

@pytest.mark.asyncio
async def test_illegal_placed_to_pickedup(client: AsyncClient):
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")
    rest_id = await get_restaurant_id(client, rest["access_token"])
    resp = await create_order_request(client, cust["access_token"], rest_id)
    order = resp.json()

    r = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {rest['access_token']}"},
        json={"status": "PICKED_UP"},
    )
    assert r.status_code == 409, f"expected 409 got {r.status_code}: {r.text}"


@pytest.mark.asyncio
async def test_illegal_placed_to_delivered(client: AsyncClient):
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")
    rest_id = await get_restaurant_id(client, rest["access_token"])
    resp = await create_order_request(client, cust["access_token"], rest_id)
    order = resp.json()

    r = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {cust['access_token']}"},
        json={"status": "DELIVERED"},
    )
    assert r.status_code == 409


# ─── Restaurant cannot accept unpaid order ───────────────────────────────────

@pytest.mark.asyncio
async def test_restaurant_cannot_accept_unpaid(client: AsyncClient):
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")
    rest_id = await get_restaurant_id(client, rest["access_token"])

    resp = await create_order_request(client, cust["access_token"], rest_id)
    order = resp.json()

    r = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {rest['access_token']}"},
        json={"status": "ACCEPTED"},
    )
    assert r.status_code == 409, f"expected 409, got {r.status_code}: {r.text}"
    assert "paid" in r.text.lower() or r.status_code == 409


# ─── Wrong role → 403 / 409 ──────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_customer_cannot_accept(client: AsyncClient):
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")
    rest_id = await get_restaurant_id(client, rest["access_token"])

    resp = await create_order_request(client, cust["access_token"], rest_id)
    order = resp.json()
    await pay_order(client, order["id"], order["total"])

    # customer tries to ACCEPT — customer role only allows CANCEL from PLACED
    r = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {cust['access_token']}"},
        json={"status": "ACCEPTED"},
    )
    assert r.status_code in (403, 409)


# ─── Ownership: other customer → 403 ─────────────────────────────────────────

@pytest.mark.asyncio
async def test_other_customer_cannot_cancel(client: AsyncClient):
    cust1 = await register_user(client, "customer")
    cust2 = await register_user(client, "customer")
    rest  = await register_user(client, "restaurant")
    rest_id = await get_restaurant_id(client, rest["access_token"])

    resp = await create_order_request(client, cust1["access_token"], rest_id)
    order = resp.json()

    r = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {cust2['access_token']}"},
        json={"status": "CANCELLED"},
    )
    assert r.status_code == 403, f"expected 403 got {r.status_code}: {r.text}"


# ─── Customer cancel while PLACED ────────────────────────────────────────────

@pytest.mark.asyncio
async def test_customer_cancel_placed(client: AsyncClient):
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")
    rest_id = await get_restaurant_id(client, rest["access_token"])

    resp = await create_order_request(client, cust["access_token"], rest_id)
    order = resp.json()

    r = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {cust['access_token']}"},
        json={"status": "CANCELLED"},
    )
    assert r.status_code == 200
    assert r.json()["status"] == "CANCELLED"


# ─── Customer cannot cancel after ACCEPTED ───────────────────────────────────

@pytest.mark.asyncio
async def test_customer_cannot_cancel_accepted(client: AsyncClient):
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")
    rest_id = await get_restaurant_id(client, rest["access_token"])

    resp = await create_order_request(client, cust["access_token"], rest_id)
    order = resp.json()
    await pay_order(client, order["id"], order["total"])

    await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {rest['access_token']}"},
        json={"status": "ACCEPTED"},
    )

    r = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {cust['access_token']}"},
        json={"status": "CANCELLED"},
    )
    assert r.status_code == 409


# ─── Idempotency: same key + same body → same order ──────────────────────────

@pytest.mark.asyncio
async def test_idempotency_same_key_same_body(client: AsyncClient):
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")
    rest_id = await get_restaurant_id(client, rest["access_token"])
    key = f"idem-{uuid.uuid4().hex}"

    r1 = await create_order_request(client, cust["access_token"], rest_id, key)
    r2 = await create_order_request(client, cust["access_token"], rest_id, key)
    assert r1.status_code == 201
    assert r2.status_code in (200, 201)
    assert r1.json()["id"] == r2.json()["id"], "Same key should return same order"


# ─── Idempotency: same key + different body → 409 ────────────────────────────

@pytest.mark.asyncio
async def test_idempotency_same_key_different_body(client: AsyncClient):
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")
    rest_id = await get_restaurant_id(client, rest["access_token"])
    key = f"idem-diff-{uuid.uuid4().hex}"

    headers = {"Authorization": f"Bearer {cust['access_token']}", "Idempotency-Key": key}
    r1 = await client.post("/api/orders", headers=headers, json={
        "restaurant_id": rest_id,
        "items": [{"name": "Pizza", "qty": 1, "price": 30000}],
        "delivery": {"lat": 12.9716, "lng": 77.5946},
    })
    assert r1.status_code == 201

    r2 = await client.post("/api/orders", headers=headers, json={
        "restaurant_id": rest_id,
        "items": [{"name": "Burger", "qty": 2, "price": 25000}],  # different body
        "delivery": {"lat": 12.9716, "lng": 77.5946},
    })
    assert r2.status_code == 409, f"expected 409 got {r2.status_code}: {r2.text}"


# ─── Parallel idempotency: 10 concurrent → exactly 1 order ──────────────────

@pytest.mark.asyncio
async def test_parallel_idempotency_one_order(client: AsyncClient):
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")
    rest_id = await get_restaurant_id(client, rest["access_token"])
    key = f"parallel-{uuid.uuid4().hex}"

    body = {
        "restaurant_id": rest_id,
        "items": [{"name": "Fries", "qty": 1, "price": 10000}],
        "delivery": {"lat": 12.9716, "lng": 77.5946},
    }
    headers = {"Authorization": f"Bearer {cust['access_token']}", "Idempotency-Key": key}

    tasks = [client.post("/api/orders", headers=headers, json=body) for _ in range(10)]
    responses = await asyncio.gather(*tasks, return_exceptions=True)

    ids = set()
    for r in responses:
        if isinstance(r, Exception):
            continue
        if r.status_code in (200, 201):
            ids.add(r.json()["id"])
    assert len(ids) == 1, f"Expected exactly 1 order, got {len(ids)}: {ids}"


# ─── Two different customers, same key → two separate orders ─────────────────

@pytest.mark.asyncio
async def test_two_customers_same_key_two_orders(client: AsyncClient):
    cust1 = await register_user(client, "customer")
    cust2 = await register_user(client, "customer")
    rest  = await register_user(client, "restaurant")
    rest_id = await get_restaurant_id(client, rest["access_token"])
    key = "shared-key-across-customers"

    r1 = await create_order_request(client, cust1["access_token"], rest_id, key)
    r2 = await create_order_request(client, cust2["access_token"], rest_id, key)
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.json()["id"] != r2.json()["id"], "Different customers must get different orders"


# ─── No idempotency key → creates new order each time ────────────────────────

@pytest.mark.asyncio
async def test_no_idempotency_key(client: AsyncClient):
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")
    rest_id = await get_restaurant_id(client, rest["access_token"])

    r1 = await create_order_request(client, cust["access_token"], rest_id)
    r2 = await create_order_request(client, cust["access_token"], rest_id)
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.json()["id"] != r2.json()["id"], "No key means two distinct orders"
