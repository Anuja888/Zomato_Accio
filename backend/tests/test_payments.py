"""Payment webhook: valid, forged, stale, duplicate tests."""
import hashlib
import hmac
import json
import time
import uuid
import pytest
from httpx import AsyncClient

from app.core.config import settings
from tests.conftest import make_webhook_payload, register_user, create_order


def make_forged_payload(order_id: str, amount: int) -> tuple[bytes, str]:
    body = json.dumps({
        "id": f"evt_{uuid.uuid4().hex}",
        "type": "payment.succeeded",
        "data": {"order_id": order_id, "amount": amount},
    }).encode()
    t = str(int(time.time()))
    return body, f"t={t},v1=forgedsignature"


def make_stale_payload(order_id: str, amount: int) -> tuple[bytes, str]:
    body = json.dumps({
        "id": f"evt_{uuid.uuid4().hex}",
        "type": "payment.succeeded",
        "data": {"order_id": order_id, "amount": amount},
    }).encode()
    t = str(int(time.time()) - 400)  # 400 seconds ago > 300 threshold
    payload = f"{t}.".encode() + body
    sig = hmac.new(settings.PAYMENT_WEBHOOK_SECRET.encode(), payload, hashlib.sha256).hexdigest()
    return body, f"t={t},v1={sig}"


@pytest.mark.asyncio
async def test_valid_webhook(client: AsyncClient):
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

    body, sig = make_webhook_payload(order["id"], order["total"])
    pay_resp = await client.post(
        "/api/payments/webhook",
        content=body,
        headers={"X-Signature": sig, "Content-Type": "application/json"},
    )
    assert pay_resp.status_code == 200

    # Order should now be paid
    order_resp = await client.get(
        f"/api/orders/{order['id']}",
        headers={"Authorization": f"Bearer {cust['access_token']}"},
    )
    assert order_resp.json()["is_paid"] is True


@pytest.mark.asyncio
async def test_forged_webhook_rejected(client: AsyncClient):
    body, sig = make_forged_payload("fake-order-id", 1000)
    resp = await client.post(
        "/api/payments/webhook",
        content=body,
        headers={"X-Signature": sig, "Content-Type": "application/json"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_stale_webhook_rejected(client: AsyncClient):
    body, sig = make_stale_payload("fake-order-id", 1000)
    resp = await client.post(
        "/api/payments/webhook",
        content=body,
        headers={"X-Signature": sig, "Content-Type": "application/json"},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_duplicate_webhook_idempotent(client: AsyncClient):
    """Same event ID sent twice: second is no-op."""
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

    event_id = f"evt_{uuid.uuid4().hex}"
    body, sig = make_webhook_payload(order["id"], order["total"], event_id)

    r1 = await client.post("/api/payments/webhook", content=body, headers={"X-Signature": sig, "Content-Type": "application/json"})
    assert r1.status_code == 200

    # Resend same event (must rebuild signature with same timestamp — use mock_pay instead)
    r2 = await client.post("/api/payments/webhook", content=body, headers={"X-Signature": sig, "Content-Type": "application/json"})
    # Second call should be rejected due to stale timestamp unless sent immediately
    # Due to timing, just check it doesn't create a duplicate
    from app.models.payment import PaymentEvent
    async with TestSessionLocal() as db:
        from sqlalchemy import func
        count = (await db.execute(
            select(func.count(PaymentEvent.id)).where(PaymentEvent.id == event_id)
        )).scalar()
    assert count == 1  # Only one event record


@pytest.mark.asyncio
async def test_missing_signature_rejected(client: AsyncClient):
    body = json.dumps({"id": "x", "type": "payment.succeeded", "data": {"order_id": "y", "amount": 100}}).encode()
    resp = await client.post("/api/payments/webhook", content=body, headers={"Content-Type": "application/json"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_amount_mismatch_rejected(client: AsyncClient):
    """Payment amount that doesn't match order total should be rejected."""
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

    # Wrong amount
    body, sig = make_webhook_payload(order["id"], order["total"] + 100)
    pay_resp = await client.post(
        "/api/payments/webhook",
        content=body,
        headers={"X-Signature": sig, "Content-Type": "application/json"},
    )
    assert pay_resp.status_code == 422


@pytest.mark.asyncio
async def test_payment_for_cancelled_order_flagged(client: AsyncClient):
    """Payment for cancelled order is stored and flagged for refund."""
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

    # Cancel order
    await client.post(
        f"/api/orders/{order['id']}/status",
        headers={"Authorization": f"Bearer {cust['access_token']}"},
        json={"status": "CANCELLED"},
    )

    # Now pay
    body, sig = make_webhook_payload(order["id"], order["total"])
    pay_resp = await client.post(
        "/api/payments/webhook",
        content=body,
        headers={"X-Signature": sig, "Content-Type": "application/json"},
    )
    assert pay_resp.status_code == 200

    # Order should still be CANCELLED
    order_resp = await client.get(
        f"/api/orders/{order['id']}",
        headers={"Authorization": f"Bearer {cust['access_token']}"},
    )
    assert order_resp.json()["status"] == "CANCELLED"

    # Payment event should be flagged
    from app.models.payment import PaymentEvent
    async with TestSessionLocal() as db:
        events = (await db.execute(
            select(PaymentEvent).where(PaymentEvent.order_id == order["id"])
        )).scalars().all()
    assert len(events) == 1
    assert events[0].flagged_for_refund is True
