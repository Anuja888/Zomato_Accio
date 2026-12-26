"""State machine, roles, ownership, and idempotency tests."""
import asyncio
import pytest
import pytest_asyncio
from httpx import AsyncClient

from tests.conftest import register_user, create_order, make_webhook_payload


@pytest.mark.asyncio
async def test_order_happy_path(client: AsyncClient):
    """Full PLACED → ACCEPTED → READY flow."""
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")
    cust_token = cust["access_token"]
    rest_token = rest["access_token"]

    # Get restaurant id
    me_resp = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {rest_token}"})
    rest_user_id = me_resp.json()["id"]

    rest_list = await client.get("/api/restaurants")
    restaurants = rest_list.json()["restaurants"]
    my_rest = next((r for r in restaurants if True), None)

    # Actually get it via admin
    from tests.conftest import TestSessionLocal
    from sqlalchemy import select
    from app.models.restaurant import Restaurant
    async with TestSessionLocal() as db:
        result = await db.execute(select(Restaurant).where(Restaurant.user_id == rest_user_id))
        restaurant = result.scalar_one_or_none()
    assert restaurant

    # Create order
    resp = await create_order(client, cust_token, restaurant.id)
    assert resp.status_code == 201
    order = resp.json()
    assert order["status"] == "PLACED"
    assert "id" in order
    assert "total" in order

    # Pay for order
    body, sig = make_webhook_payload(order["id"], order["total"])
    pay_resp = await client.post(
        "/api/payments/webhook",
        content=body,
        headers={"X-Signature": sig, "Content-Type": "application/json"},
    )
    assert pay_resp.status_code == 200

    # Restaurant accepts
    acc_resp = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {rest_token}"},
        json={"status": "ACCEPTED"},
    )
    assert acc_resp.status_code == 200
    assert acc_resp.json()["status"] == "ACCEPTED"

    # Restaurant marks ready
    ready_resp = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {rest_token}"},
        json={"status": "READY"},
    )
    assert ready_resp.status_code == 200
    assert ready_resp.json()["status"] == "READY"


@pytest.mark.asyncio
async def test_illegal_transition(client: AsyncClient):
    """PLACED → PICKED_UP is illegal."""
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")

    from tests.conftest import TestSessionLocal
    from sqlalchemy import select
    from app.models.restaurant import Restaurant
    async with TestSessionLocal() as db:
        result = await db.execute(select(Restaurant))
        restaurant = result.scalars().first()
    if not restaurant:
        pytest.skip("No restaurant available")

    resp = await create_order(client, cust["access_token"], restaurant.id)
    order = resp.json()

    # Try illegal transition
    ill_resp = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {rest['access_token']}"},
        json={"status": "PICKED_UP"},
    )
    assert ill_resp.status_code == 409


@pytest.mark.asyncio
async def test_restaurant_cannot_accept_unpaid(client: AsyncClient):
    """Restaurant cannot accept order without payment."""
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")

    from tests.conftest import TestSessionLocal
    from sqlalchemy import select
    from app.models.restaurant import Restaurant
    async with TestSessionLocal() as db:
        result = await db.execute(select(Restaurant).where(Restaurant.user_id == rest["user"]["id"]))
        restaurant = result.scalar_one_or_none()
    if not restaurant:
        pytest.skip("No restaurant available")

    resp = await create_order(client, cust["access_token"], restaurant.id)
    order = resp.json()

    # Try to accept without payment
    acc_resp = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {rest['access_token']}"},
        json={"status": "ACCEPTED"},
    )
    assert acc_resp.status_code == 409


@pytest.mark.asyncio
async def test_wrong_role_rejected(client: AsyncClient):
    """Customer cannot accept orders (restaurant action)."""
    cust = await register_user(client, "customer")
    cust2 = await register_user(client, "customer")

    from tests.conftest import TestSessionLocal
    from sqlalchemy import select
    from app.models.restaurant import Restaurant
    async with TestSessionLocal() as db:
        result = await db.execute(select(Restaurant))
        restaurant = result.scalars().first()
    if not restaurant:
        pytest.skip("No restaurant available")

    resp = await create_order(client, cust["access_token"], restaurant.id)
    order = resp.json()

    # Customer tries to accept
    acc_resp = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {cust['access_token']}"},
        json={"status": "ACCEPTED"},
    )
    assert acc_resp.status_code == 409  # customer can't do ACCEPTED


@pytest.mark.asyncio
async def test_ownership_check(client: AsyncClient):
    """Other customer cannot update another's order."""
    cust1 = await register_user(client, "customer")
    cust2 = await register_user(client, "customer")

    from tests.conftest import TestSessionLocal
    from sqlalchemy import select
    from app.models.restaurant import Restaurant
    async with TestSessionLocal() as db:
        result = await db.execute(select(Restaurant))
        restaurant = result.scalars().first()
    if not restaurant:
        pytest.skip("No restaurant available")

    resp = await create_order(client, cust1["access_token"], restaurant.id)
    order = resp.json()

    # cust2 tries to cancel cust1's order
    cancel_resp = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {cust2['access_token']}"},
        json={"status": "CANCELLED"},
    )
    assert cancel_resp.status_code == 403


@pytest.mark.asyncio
async def test_idempotency_same_key_same_body(client: AsyncClient):
    """Same key + same body returns same order."""
    cust = await register_user(client, "customer")

    from tests.conftest import TestSessionLocal
    from sqlalchemy import select
    from app.models.restaurant import Restaurant
    async with TestSessionLocal() as db:
        result = await db.execute(select(Restaurant))
        restaurant = result.scalars().first()
    if not restaurant:
        pytest.skip("No restaurant available")

    key = "idem-test-001"
    resp1 = await create_order(client, cust["access_token"], restaurant.id, key)
    resp2 = await create_order(client, cust["access_token"], restaurant.id, key)
    assert resp1.status_code == 201
    assert resp2.status_code == 201
    assert resp1.json()["id"] == resp2.json()["id"]


@pytest.mark.asyncio
async def test_idempotency_same_key_different_body(client: AsyncClient):
    """Same key + different body returns 409."""
    import uuid
    cust = await register_user(client, "customer")

    from tests.conftest import TestSessionLocal
    from sqlalchemy import select
    from app.models.restaurant import Restaurant
    async with TestSessionLocal() as db:
        result = await db.execute(select(Restaurant))
        restaurant = result.scalars().first()
    if not restaurant:
        pytest.skip("No restaurant available")

    key = f"idem-test-{uuid.uuid4().hex[:8]}"
    headers = {"Authorization": f"Bearer {cust['access_token']}", "Idempotency-Key": key}

    # First request
    resp1 = await client.post("/api/orders", headers=headers, json={
        "restaurant_id": restaurant.id,
        "items": [{"name": "Pizza", "qty": 1, "price": 30000}],
        "delivery": {"lat": 12.9716, "lng": 77.5946},
    })
    assert resp1.status_code == 201

    # Second request with different body
    resp2 = await client.post("/api/orders", headers=headers, json={
        "restaurant_id": restaurant.id,
        "items": [{"name": "Burger", "qty": 2, "price": 25000}],  # different
        "delivery": {"lat": 12.9716, "lng": 77.5946},
    })
    assert resp2.status_code == 409


@pytest.mark.asyncio
async def test_parallel_idempotency(client: AsyncClient):
    """Concurrent requests with same idempotency key create exactly one order."""
    import uuid
    cust = await register_user(client, "customer")

    from tests.conftest import TestSessionLocal
    from sqlalchemy import select
    from app.models.restaurant import Restaurant
    async with TestSessionLocal() as db:
        result = await db.execute(select(Restaurant))
        restaurant = result.scalars().first()
    if not restaurant:
        pytest.skip("No restaurant available")

    key = f"parallel-{uuid.uuid4().hex}"
    body = {
        "restaurant_id": restaurant.id,
        "items": [{"name": "Fries", "qty": 1, "price": 10000}],
        "delivery": {"lat": 12.9716, "lng": 77.5946},
    }
    headers = {"Authorization": f"Bearer {cust['access_token']}", "Idempotency-Key": key}

    # Fire 5 concurrent requests
    tasks = [client.post("/api/orders", headers=headers, json=body) for _ in range(5)]
    responses = await asyncio.gather(*tasks)

    # Collect order IDs from successful responses
    order_ids = set()
    for r in responses:
        if r.status_code in (200, 201):
            order_ids.add(r.json()["id"])
        elif r.status_code == 409:
            pass  # duplicate key with different body scenario

    # Exactly one unique order
    assert len(order_ids) == 1


@pytest.mark.asyncio
async def test_customer_cancel_placed(client: AsyncClient):
    """Customer can cancel while PLACED."""
    cust = await register_user(client, "customer")

    from tests.conftest import TestSessionLocal
    from sqlalchemy import select
    from app.models.restaurant import Restaurant
    async with TestSessionLocal() as db:
        result = await db.execute(select(Restaurant))
        restaurant = result.scalars().first()
    if not restaurant:
        pytest.skip("No restaurant available")

    resp = await create_order(client, cust["access_token"], restaurant.id)
    order = resp.json()

    cancel_resp = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {cust['access_token']}"},
        json={"status": "CANCELLED"},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "CANCELLED"


@pytest.mark.asyncio
async def test_customer_cannot_cancel_accepted(client: AsyncClient):
    """Customer cannot cancel after ACCEPTED."""
    cust = await register_user(client, "customer")
    rest = await register_user(client, "restaurant")

    from tests.conftest import TestSessionLocal
    from sqlalchemy import select
    from app.models.restaurant import Restaurant
    async with TestSessionLocal() as db:
        result = await db.execute(select(Restaurant).where(Restaurant.user_id == rest["user"]["id"]))
        restaurant = result.scalar_one_or_none()
    if not restaurant:
        pytest.skip("No restaurant available")

    resp = await create_order(client, cust["access_token"], restaurant.id)
    order = resp.json()

    # Pay
    body, sig = make_webhook_payload(order["id"], order["total"])
    await client.post("/api/payments/webhook", content=body, headers={"X-Signature": sig, "Content-Type": "application/json"})

    # Restaurant accepts
    await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {rest['access_token']}"},
        json={"status": "ACCEPTED"},
    )

    # Customer tries to cancel
    cancel_resp = await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {cust['access_token']}"},
        json={"status": "CANCELLED"},
    )
    assert cancel_resp.status_code == 409
