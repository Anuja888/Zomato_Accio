import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Header, Request
from pydantic import BaseModel, field_validator
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.idempotency import IdempotencyKey
from app.models.order import Order, OrderItem, OrderTimeline
from app.models.restaurant import Restaurant
from app.models.rider import Rider
from app.models.user import User
from app.models.offer import Offer
from app.services.pubsub import publish_order_event
from app.workers.dispatch_worker import enqueue_dispatch

router = APIRouter(prefix="/orders", tags=["orders"])

# State machine
TRANSITIONS = {
    "restaurant": {
        "PLACED": ["ACCEPTED", "CANCELLED"],
        "ACCEPTED": ["READY", "CANCELLED"],
    },
    "rider": {
        "READY": ["PICKED_UP"],
        "PICKED_UP": ["DELIVERED"],
    },
    "customer": {
        "PLACED": ["CANCELLED"],
    },
    "admin": {
        "PLACED": ["ACCEPTED", "CANCELLED"],
        "ACCEPTED": ["READY", "CANCELLED"],
        "READY": ["PICKED_UP", "CANCELLED"],
        "PICKED_UP": ["DELIVERED", "CANCELLED"],
    },
}


class OrderItemIn(BaseModel):
    name: str
    qty: int
    price: int  # unit price in paise

    @field_validator("qty")
    @classmethod
    def qty_positive(cls, v):
        if v <= 0:
            raise ValueError("qty must be positive")
        return v

    @field_validator("price")
    @classmethod
    def price_positive(cls, v):
        if v <= 0:
            raise ValueError("price must be positive")
        return v


class DeliveryLocation(BaseModel):
    lat: float
    lng: float

    @field_validator("lat")
    @classmethod
    def lat_range(cls, v):
        if not (-90 <= v <= 90):
            raise ValueError("lat must be between -90 and 90")
        return v

    @field_validator("lng")
    @classmethod
    def lng_range(cls, v):
        if not (-180 <= v <= 180):
            raise ValueError("lng must be between -180 and 180")
        return v


class CreateOrderRequest(BaseModel):
    restaurant_id: str
    items: list[OrderItemIn]
    delivery: DeliveryLocation

    @field_validator("items")
    @classmethod
    def items_nonempty(cls, v):
        if not v:
            raise ValueError("items must not be empty")
        return v


class StatusUpdateRequest(BaseModel):
    status: str


def _order_to_dict(order: Order, items: list = None) -> dict:
    return {
        "id": order.id,
        "status": order.status,
        "total": order.total,
        "customer_id": order.customer_id,
        "restaurant_id": order.restaurant_id,
        "rider_id": order.rider_id,
        "is_paid": order.is_paid,
        "delivery": {"lat": order.delivery_lat, "lng": order.delivery_lng},
        "placed_at": order.placed_at.isoformat() if order.placed_at else None,
        "accepted_at": order.accepted_at.isoformat() if order.accepted_at else None,
        "ready_at": order.ready_at.isoformat() if order.ready_at else None,
        "picked_up_at": order.picked_up_at.isoformat() if order.picked_up_at else None,
        "delivered_at": order.delivered_at.isoformat() if order.delivered_at else None,
        "cancelled_at": order.cancelled_at.isoformat() if order.cancelled_at else None,
        "items": [
            {"name": i.name, "qty": i.qty, "price": i.price} for i in (items or [])
        ],
    }


@router.post("", status_code=201)
async def create_order(
    body: CreateOrderRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    if user.role != "customer":
        raise HTTPException(403, "Only customers can create orders")

    # Validate restaurant
    rest_result = await db.execute(
        select(Restaurant).where(Restaurant.id == body.restaurant_id, Restaurant.is_active == True)
    )
    restaurant = rest_result.scalar_one_or_none()
    if not restaurant:
        raise HTTPException(404, "Restaurant not found")

    # Compute total
    total = sum(item.qty * item.price for item in body.items)

    # Idempotency
    if idempotency_key:
        raw_body = await request.body()
        req_hash = hashlib.sha256(raw_body).hexdigest()

        # Try to find existing key
        existing_result = await db.execute(
            select(IdempotencyKey).where(
                IdempotencyKey.customer_id == user.id,
                IdempotencyKey.key == idempotency_key,
            )
        )
        existing = existing_result.scalar_one_or_none()
        if existing:
            if existing.request_hash != req_hash:
                raise HTTPException(409, "Idempotency-Key reused with different request body")
            return json.loads(existing.response_json)

        # Insert idempotency record first (handle concurrent duplicates)
        idem_id = str(uuid.uuid4())
        order_id = str(uuid.uuid4())
        order = Order(
            id=order_id,
            customer_id=user.id,
            restaurant_id=body.restaurant_id,
            status="PLACED",
            total=total,
            delivery_lat=body.delivery.lat,
            delivery_lng=body.delivery.lng,
            placed_at=datetime.now(timezone.utc),
        )
        db.add(order)
        await db.flush()

        items_db = []
        for item in body.items:
            oi = OrderItem(
                order_id=order.id,
                name=item.name,
                qty=item.qty,
                price=item.price,
            )
            db.add(oi)
            items_db.append(oi)
        await db.flush()

        timeline = OrderTimeline(
            order_id=order.id,
            status="PLACED",
            actor_id=user.id,
            actor_role="customer",
        )
        db.add(timeline)

        response_data = _order_to_dict(order, items_db)

        # Save idempotency key
        idem = IdempotencyKey(
            id=idem_id,
            customer_id=user.id,
            key=idempotency_key,
            request_hash=req_hash,
            response_json=json.dumps(response_data),
            status_code=201,
        )
        db.add(idem)

        try:
            await db.commit()
        except Exception:
            await db.rollback()
            # Concurrent duplicate: re-read
            await db.begin()
            existing2 = await db.execute(
                select(IdempotencyKey).where(
                    IdempotencyKey.customer_id == user.id,
                    IdempotencyKey.key == idempotency_key,
                )
            )
            rec = existing2.scalar_one_or_none()
            if rec:
                return json.loads(rec.response_json)
            raise

        return response_data

    # No idempotency key
    order = Order(
        customer_id=user.id,
        restaurant_id=body.restaurant_id,
        status="PLACED",
        total=total,
        delivery_lat=body.delivery.lat,
        delivery_lng=body.delivery.lng,
        placed_at=datetime.now(timezone.utc),
    )
    db.add(order)
    await db.flush()

    items_db = []
    for item in body.items:
        oi = OrderItem(order_id=order.id, name=item.name, qty=item.qty, price=item.price)
        db.add(oi)
        items_db.append(oi)

    timeline = OrderTimeline(
        order_id=order.id,
        status="PLACED",
        actor_id=user.id,
        actor_role="customer",
    )
    db.add(timeline)
    await db.commit()

    return _order_to_dict(order, items_db)


@router.get("/{order_id}")
async def get_order(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = await _get_order_authorized(order_id, user, db)
    items = await _get_items(order_id, db)
    return _order_to_dict(order, items)


@router.post("/{order_id}/status")
async def update_status(
    order_id: str,
    body: StatusUpdateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    new_status = body.status.upper()

    # Lock order
    result = await db.execute(
        select(Order).where(Order.id == order_id).with_for_update()
    )
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(404, "Order not found")

    # Authorization
    if user.role == "restaurant":
        # Must own this restaurant
        rest_result = await db.execute(
            select(Restaurant).where(Restaurant.user_id == user.id, Restaurant.id == order.restaurant_id)
        )
        if not rest_result.scalar_one_or_none():
            raise HTTPException(403, "Not your restaurant's order")
    elif user.role == "rider":
        # Must be assigned rider
        rider_result = await db.execute(
            select(Rider).where(Rider.user_id == user.id)
        )
        rider = rider_result.scalar_one_or_none()
        if not rider or order.rider_id != rider.id:
            raise HTTPException(403, "Not your order")
    elif user.role == "customer":
        if order.customer_id != user.id:
            raise HTTPException(403, "Not your order")
    # admin: no ownership check

    # Check transition allowed for role
    allowed = TRANSITIONS.get(user.role, {}).get(order.status, [])
    if new_status not in allowed:
        raise HTTPException(409, f"Cannot transition from {order.status} to {new_status} as {user.role}")

    # Restaurant ACCEPTED requires payment
    if user.role == "restaurant" and new_status == "ACCEPTED" and not order.is_paid:
        raise HTTPException(409, "Order must be paid before acceptance")

    # Rider must be the assigned one for READY→PICKED_UP, PICKED_UP→DELIVERED
    if user.role == "rider" and new_status in ("PICKED_UP", "DELIVERED"):
        rider_result = await db.execute(select(Rider).where(Rider.user_id == user.id))
        rider = rider_result.scalar_one_or_none()
        if not rider or order.rider_id != rider.id:
            raise HTTPException(403, "Not the assigned rider")

    # Idempotent: already in target state
    if order.status == new_status:
        items = await _get_items(order_id, db)
        return _order_to_dict(order, items)

    # Apply transition
    now = datetime.now(timezone.utc)
    old_status = order.status
    order.status = new_status
    order.updated_at = now

    if new_status == "ACCEPTED":
        order.accepted_at = now
        order.expected_ready_at = now + timedelta(minutes=15)
    elif new_status == "READY":
        order.ready_at = now
    elif new_status == "PICKED_UP":
        order.picked_up_at = now
    elif new_status == "DELIVERED":
        order.delivered_at = now
        # Release active slot
        rider_result = await db.execute(
            select(Rider).where(Rider.id == order.rider_id).with_for_update()
        )
        rider = rider_result.scalar_one_or_none()
        if rider and rider.active_count > 0:
            rider.active_count -= 1
        if rider:
            rider.total_deliveries += 1
    elif new_status == "CANCELLED":
        order.cancelled_at = now
        # Release reserved slots and expire offers
        await _cancel_order_offers(db, order)

    # Timeline
    timeline = OrderTimeline(
        order_id=order.id,
        status=new_status,
        actor_id=user.id,
        actor_role=user.role,
    )
    db.add(timeline)

    # If READY, enqueue dispatch (in same transaction)
    if new_status == "READY":
        await enqueue_dispatch(db, order.id)

    await db.commit()

    # Publish event
    await publish_order_event(order.id, {"type": "status_change", "status": new_status})

    items = await _get_items(order_id, db)
    return _order_to_dict(order, items)


async def _cancel_order_offers(db: AsyncSession, order: Order):
    """Expire all PENDING offers for a cancelled order and release slots."""
    result = await db.execute(
        select(Offer).where(Offer.order_id == order.id, Offer.status == "PENDING").with_for_update()
    )
    pending_offers = result.scalars().all()
    for offer in pending_offers:
        offer.status = "EXPIRED"
        offer.updated_at = datetime.now(timezone.utc)
        # Release slot
        from app.models.rider import Rider
        rider_result = await db.execute(
            select(Rider).where(Rider.id == offer.rider_id).with_for_update()
        )
        rider = rider_result.scalar_one_or_none()
        if rider and rider.reserved_count > 0:
            rider.reserved_count -= 1

    # Cancel dispatch job
    from app.models.dispatch_job import DispatchJob
    job_result = await db.execute(
        select(DispatchJob).where(DispatchJob.order_id == order.id).with_for_update()
    )
    job = job_result.scalar_one_or_none()
    if job:
        job.status = "CANCELLED"


async def _get_order_authorized(order_id: str, user: User, db: AsyncSession) -> Order:
    result = await db.execute(select(Order).where(Order.id == order_id))
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(404, "Order not found")

    if user.role == "admin":
        return order
    if user.role == "customer" and order.customer_id == user.id:
        return order
    if user.role == "restaurant":
        rest = await db.execute(
            select(Restaurant).where(Restaurant.user_id == user.id, Restaurant.id == order.restaurant_id)
        )
        if rest.scalar_one_or_none():
            return order
    if user.role == "rider":
        rider = await db.execute(select(Rider).where(Rider.user_id == user.id))
        r = rider.scalar_one_or_none()
        if r and order.rider_id == r.id:
            return order

    raise HTTPException(403, "Not authorized to view this order")


async def _get_items(order_id: str, db: AsyncSession) -> list:
    result = await db.execute(select(OrderItem).where(OrderItem.order_id == order_id))
    return result.scalars().all()


@router.get("/{order_id}/timeline")
async def get_timeline(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await _get_order_authorized(order_id, user, db)
    result = await db.execute(
        select(OrderTimeline).where(OrderTimeline.order_id == order_id).order_by(OrderTimeline.created_at)
    )
    events = result.scalars().all()
    return {
        "timeline": [
            {
                "status": e.status,
                "actor_id": e.actor_id,
                "actor_role": e.actor_role,
                "note": e.note,
                "timestamp": e.created_at.isoformat(),
            }
            for e in events
        ]
    }


class RatingRequest(BaseModel):
    score: int

    @field_validator("score")
    @classmethod
    def score_range(cls, v):
        if not (1 <= v <= 5):
            raise ValueError("score must be between 1 and 5")
        return v


@router.post("/{order_id}/rate")
async def rate_order(
    order_id: str,
    body: RatingRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role != "customer":
        raise HTTPException(403, "Only customers can rate orders")

    order_result = await db.execute(
        select(Order).where(Order.id == order_id, Order.customer_id == user.id)
    )
    order = order_result.scalar_one_or_none()
    if not order:
        raise HTTPException(404, "Order not found")
    if order.status != "DELIVERED":
        raise HTTPException(409, "Can only rate delivered orders")
    if not order.rider_id:
        raise HTTPException(409, "No rider to rate")

    # Check already rated
    from app.models.rating import Rating
    existing = await db.execute(
        select(Rating).where(Rating.order_id == order_id, Rating.customer_id == user.id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(409, "Already rated this order")

    rating = Rating(
        order_id=order_id,
        rider_id=order.rider_id,
        customer_id=user.id,
        score=body.score,
    )
    db.add(rating)

    # Update rider rolling average
    rider_result = await db.execute(
        select(Rider).where(Rider.id == order.rider_id).with_for_update()
    )
    rider = rider_result.scalar_one_or_none()
    if rider:
        total = rider.rating * rider.rating_count + body.score
        rider.rating_count += 1
        rider.rating = total / rider.rating_count

    await db.commit()
    return {"message": "Rating submitted"}
