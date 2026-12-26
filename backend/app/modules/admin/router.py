from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timezone, timedelta
from typing import Optional
from pydantic import BaseModel

from app.core.database import get_db
from app.core.deps import require_admin
from app.models.order import Order, OrderTimeline
from app.models.rider import Rider
from app.models.restaurant import Restaurant
from app.models.user import User
from app.models.offer import Offer
from app.models.payment import PaymentEvent
from app.models.settings import SystemSettings

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/stats")
async def get_stats(
    days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
    _=Depends(require_admin),
):
    since = datetime.now(timezone.utc) - timedelta(days=days)

    total_orders = await db.execute(
        select(func.count(Order.id)).where(Order.placed_at >= since)
    )
    total = total_orders.scalar() or 0

    delivered = await db.execute(
        select(func.count(Order.id)).where(Order.status == "DELIVERED", Order.placed_at >= since)
    )
    delivered_count = delivered.scalar() or 0

    success_rate = (delivered_count / total * 100) if total > 0 else 0

    # Avg dispatch time: time from READY to rider assignment (accepted_at - ready_at)
    dispatch_times = await db.execute(
        select(
            func.avg(
                func.extract("epoch", Order.accepted_at) - func.extract("epoch", Order.ready_at)
            )
        ).where(
            Order.ready_at.isnot(None),
            Order.accepted_at.isnot(None),
            Order.placed_at >= since,
        )
    )
    avg_dispatch_seconds = dispatch_times.scalar() or 0

    revenue = await db.execute(
        select(func.sum(Order.total)).where(
            Order.status == "DELIVERED",
            Order.placed_at >= since,
        )
    )
    total_revenue = revenue.scalar() or 0

    return {
        "total_orders": total,
        "delivered_orders": delivered_count,
        "success_rate": round(success_rate, 1),
        "avg_dispatch_seconds": round(float(avg_dispatch_seconds), 1),
        "total_revenue": total_revenue,
        "period_days": days,
    }


@router.get("/orders")
async def list_orders(
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _=Depends(require_admin),
):
    query = select(Order)
    if status:
        query = query.where(Order.status == status.upper())
    query = query.order_by(Order.placed_at.desc()).offset((page - 1) * per_page).limit(per_page)

    result = await db.execute(query)
    orders = result.scalars().all()

    count_q = select(func.count(Order.id))
    if status:
        count_q = count_q.where(Order.status == status.upper())
    total = (await db.execute(count_q)).scalar()

    return {
        "orders": [
            {
                "id": o.id,
                "status": o.status,
                "total": o.total,
                "customer_id": o.customer_id,
                "restaurant_id": o.restaurant_id,
                "rider_id": o.rider_id,
                "placed_at": o.placed_at.isoformat(),
            }
            for o in orders
        ],
        "total": total,
        "page": page,
        "per_page": per_page,
    }


@router.get("/riders")
async def list_riders(
    db: AsyncSession = Depends(get_db),
    _=Depends(require_admin),
):
    result = await db.execute(
        select(Rider, User).join(User, User.id == Rider.user_id)
    )
    rows = result.all()

    from app.services.location_service import is_rider_online
    riders_out = []
    for rider, user in rows:
        online = await is_rider_online(rider.id)
        riders_out.append({
            "id": rider.id,
            "user_id": rider.user_id,
            "name": user.full_name,
            "email": user.email,
            "capacity": rider.capacity,
            "active_count": rider.active_count,
            "reserved_count": rider.reserved_count,
            "total_deliveries": rider.total_deliveries,
            "rating": round(rider.rating, 2) if rider.rating_count > 0 else None,
            "is_online": online,
            "is_active": rider.is_active,
        })
    return {"riders": riders_out}


@router.get("/restaurants")
async def list_restaurants(
    db: AsyncSession = Depends(get_db),
    _=Depends(require_admin),
):
    result = await db.execute(
        select(Restaurant, User).join(User, User.id == Restaurant.user_id)
    )
    rows = result.all()
    return {
        "restaurants": [
            {
                "id": r.id,
                "name": r.name,
                "user_id": r.user_id,
                "email": u.email,
                "lat": r.lat,
                "lng": r.lng,
                "is_active": r.is_active,
            }
            for r, u in rows
        ]
    }


@router.get("/payments")
async def list_payments(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _=Depends(require_admin),
):
    result = await db.execute(
        select(PaymentEvent)
        .order_by(PaymentEvent.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    events = result.scalars().all()
    total = (await db.execute(select(func.count(PaymentEvent.id)))).scalar()

    return {
        "events": [
            {
                "id": e.id,
                "order_id": e.order_id,
                "event_type": e.event_type,
                "amount": e.amount,
                "flagged_for_refund": e.flagged_for_refund,
                "created_at": e.created_at.isoformat(),
            }
            for e in events
        ],
        "total": total,
    }


class SettingsUpdate(BaseModel):
    dispatch_radius_km: Optional[float] = None
    offer_timeout_seconds: Optional[int] = None
    rider_speed_kmh: Optional[float] = None


@router.get("/settings")
async def get_settings(
    db: AsyncSession = Depends(get_db),
    _=Depends(require_admin),
):
    result = await db.execute(select(SystemSettings))
    rows = result.scalars().all()
    return {r.key: r.value for r in rows}


@router.put("/settings")
async def update_settings(
    body: SettingsUpdate,
    db: AsyncSession = Depends(get_db),
    _=Depends(require_admin),
):
    updates = {}
    if body.dispatch_radius_km is not None:
        updates["dispatch_radius_km"] = str(body.dispatch_radius_km)
    if body.offer_timeout_seconds is not None:
        updates["offer_timeout_seconds"] = str(body.offer_timeout_seconds)
    if body.rider_speed_kmh is not None:
        updates["rider_speed_kmh"] = str(body.rider_speed_kmh)

    for key, value in updates.items():
        result = await db.execute(select(SystemSettings).where(SystemSettings.key == key))
        setting = result.scalar_one_or_none()
        if setting:
            setting.value = value
            setting.updated_at = datetime.now(timezone.utc)
        else:
            db.add(SystemSettings(key=key, value=value, updated_at=datetime.now(timezone.utc)))

    await db.commit()
    return {"message": "Settings updated", "updated": updates}


@router.delete("/orders/{order_id}")
async def admin_cancel_order(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    user=Depends(require_admin),
):
    result = await db.execute(
        select(Order).where(Order.id == order_id).with_for_update()
    )
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(404, "Order not found")
    if order.status == "DELIVERED":
        raise HTTPException(409, "Cannot cancel a delivered order")

    from app.modules.orders.router import _cancel_order_offers
    await _cancel_order_offers(db, order)

    order.status = "CANCELLED"
    order.cancelled_at = datetime.now(timezone.utc)
    order.cancel_reason = "Admin cancellation"

    timeline = OrderTimeline(
        order_id=order_id,
        status="CANCELLED",
        actor_id=user.id,
        actor_role="admin",
        note="Admin cancellation",
    )
    db.add(timeline)
    await db.commit()

    from app.services.pubsub import publish_order_event
    await publish_order_event(order_id, {"type": "status_change", "status": "CANCELLED"})

    return {"message": "Order cancelled"}
