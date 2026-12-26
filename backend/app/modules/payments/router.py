from fastapi import APIRouter, Depends, HTTPException, Header, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timezone
from pydantic import BaseModel

from app.core.database import get_db
from app.core.config import settings
from app.core.security import verify_webhook_signature
from app.core.deps import get_current_user
from app.models.order import Order, OrderTimeline
from app.models.payment import PaymentEvent
from app.models.user import User
from app.services.pubsub import publish_order_event

router = APIRouter(prefix="/payments", tags=["payments"])


class MockPaymentRequest(BaseModel):
    order_id: str
    amount: int  # in paise


@router.post("/mock-pay")
async def mock_payment(
    body: MockPaymentRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Frontend endpoint that creates and processes a mock payment event internally."""
    if user.role != "customer":
        raise HTTPException(403, "Only customers can pay")

    order_result = await db.execute(
        select(Order).where(Order.id == body.order_id, Order.customer_id == user.id)
    )
    order = order_result.scalar_one_or_none()
    if not order:
        raise HTTPException(404, "Order not found")
    if order.status not in ("PLACED",):
        raise HTTPException(409, f"Order in status {order.status} cannot be paid now")
    if order.is_paid:
        raise HTTPException(409, "Order already paid")
    if body.amount != order.total:
        raise HTTPException(422, f"Amount {body.amount} does not match order total {order.total}")

    # Simulate failure for specific amounts (for testing)
    if body.amount == 1:
        raise HTTPException(402, "Payment declined (test failure)")

    # Process payment directly (secret never reaches browser)
    import uuid
    import hashlib
    import hmac
    import time
    import json
    import httpx

    event_id = f"mock_{uuid.uuid4().hex}"
    event_body = json.dumps({
        "id": event_id,
        "type": "payment.succeeded",
        "data": {"order_id": body.order_id, "amount": body.amount},
    }).encode()

    t = str(int(time.time()))
    payload = f"{t}.".encode() + event_body
    sig = hmac.new(settings.PAYMENT_WEBHOOK_SECRET.encode(), payload, hashlib.sha256).hexdigest()  # type: ignore
    signature_header = f"t={t},v1={sig}"

    # Process via webhook logic directly (avoid HTTP round-trip in tests)
    await _process_payment_event(
        event_id=event_id,
        order_id=body.order_id,
        amount=body.amount,
        db=db,
    )

    return {"message": "Payment processed", "event_id": event_id}


async def _process_payment_event(event_id: str, order_id: str, amount: int, db: AsyncSession):
    """Core payment processing logic, shared between webhook and mock-pay."""
    # Idempotent check
    existing = await db.execute(
        select(PaymentEvent).where(PaymentEvent.id == event_id)
    )
    if existing.scalar_one_or_none():
        return  # duplicate, no-op

    # Lock order
    order_result = await db.execute(
        select(Order).where(Order.id == order_id).with_for_update()
    )
    order = order_result.scalar_one_or_none()
    if not order:
        # Store event even if order not found (flag for investigation)
        event = PaymentEvent(
            id=event_id,
            order_id=order_id,
            event_type="payment.succeeded",
            amount=amount,
            flagged_for_refund=True,
        )
        db.add(event)
        await db.commit()
        return

    # Amount must match order total
    if amount != order.total:
        raise HTTPException(422, f"Payment amount {amount} does not match order total {order.total}")

    flagged = False
    if order.status == "CANCELLED":
        # Payment for cancelled order: store and flag for refund
        flagged = True
    else:
        order.is_paid = True
        order.payment_event_id = event_id
        order.updated_at = datetime.now(timezone.utc)

        timeline = OrderTimeline(
            order_id=order_id,
            status="PAYMENT_RECEIVED",
            actor_id=None,
            actor_role="system",
            note=f"Payment event {event_id}",
        )
        db.add(timeline)

    event = PaymentEvent(
        id=event_id,
        order_id=order_id,
        event_type="payment.succeeded",
        amount=amount,
        flagged_for_refund=flagged,
    )
    db.add(event)
    await db.commit()

    if not flagged:
        await publish_order_event(order_id, {"type": "payment_received", "order_id": order_id})


@router.post("/webhook")
async def payment_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
    x_signature: str = Header(None, alias="X-Signature"),
):
    raw_body = await request.body()

    if not x_signature:
        raise HTTPException(401, "Missing X-Signature header")

    valid, reason = verify_webhook_signature(raw_body, x_signature, settings.PAYMENT_WEBHOOK_SECRET)
    if not valid:
        if reason == "timestamp_too_old":
            raise HTTPException(400, "Webhook timestamp too old")
        raise HTTPException(401, f"Invalid signature: {reason}")

    try:
        import json
        body = json.loads(raw_body)
    except Exception:
        raise HTTPException(400, "Invalid JSON body")

    event_id = body.get("id")
    event_type = body.get("type")
    data = body.get("data", {})
    order_id = data.get("order_id")
    amount = data.get("amount")

    if not all([event_id, event_type, order_id, amount is not None]):
        raise HTTPException(422, "Missing required fields")

    if event_type != "payment.succeeded":
        return {"message": "Event type not handled"}

    await _process_payment_event(
        event_id=str(event_id),
        order_id=str(order_id),
        amount=int(amount),
        db=db,
    )

    return {"message": "Webhook processed"}
