from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, text, and_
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
    """
    Dispatch time = ready_at → rider_assigned_at.
    Only orders where rider_assigned_at > ready_at are counted
    (guards against legacy rows where rider_assigned_at is NULL or timestamp anomalies).
    """
    since = datetime.now(timezone.utc) - timedelta(days=days)

    total_res = await db.execute(
        select(func.count(Order.id)).where(Order.placed_at >= since)
    )
    total = total_res.scalar() or 0

    delivered_res = await db.execute(
        select(func.count(Order.id)).where(
            Order.status == "DELIVERED",
            Order.placed_at >= since,
        )
    )
    delivered_count = delivered_res.scalar() or 0

    success_rate = round((delivered_count / total * 100), 1) if total > 0 else 0.0

    # Dispatch time: READY → rider_assigned_at (seconds). Only valid rows.
    dispatch_res = await db.execute(
        select(
            func.avg(
                func.extract("epoch", Order.rider_assigned_at)
                - func.extract("epoch", Order.ready_at)
            )
        ).where(
            Order.ready_at.isnot(None),
            Order.rider_assigned_at.isnot(None),
            # sanity: rider was assigned AFTER order became ready
            Order.rider_assigned_at > Order.ready_at,
            Order.placed_at >= since,
        )
    )
    avg_dispatch_seconds = float(dispatch_res.scalar() or 0)

    revenue_res = await db.execute(
        select(func.sum(Order.total)).where(
            Order.status == "DELIVERED",
            Order.placed_at >= since,
        )
    )
    total_revenue = int(revenue_res.scalar() or 0)

    # Orders per day for trend (IST = UTC+5:30, so offset by 330 minutes)
    # Group by DATE(placed_at AT TIME ZONE 'Asia/Kolkata')
    trend_res = await db.execute(
        text("""
            SELECT
                (placed_at AT TIME ZONE 'Asia/Kolkata')::date AS day,
                COUNT(*) AS cnt
            FROM orders
            WHERE placed_at >= :since
            GROUP BY day
            ORDER BY day
        """),
        {"since": since},
    )
    trend = [
        {"date": str(row[0]), "orders": int(row[1])}
        for row in trend_res.fetchall()
    ]

    # Top areas: group by delivery coordinates rounded to 2 decimal places
    # (represents roughly 1 km grid squares)
    top_areas_res = await db.execute(
        text("""
            SELECT
                ROUND(delivery_lat::numeric, 1) AS lat_zone,
                ROUND(delivery_lng::numeric, 1) AS lng_zone,
                COUNT(*) AS cnt
            FROM orders
            WHERE placed_at >= :since
            GROUP BY lat_zone, lng_zone
            ORDER BY cnt DESC
            LIMIT 5
        """),
        {"since": since},
    )
    top_areas_rows = top_areas_res.fetchall()
    total_area_orders = sum(r[2] for r in top_areas_rows) or 1
    top_areas = [
        {
            "zone": f"{row[0]:.1f}°N, {row[1]:.1f}°E",
            "count": int(row[2]),
            "pct": round(row[2] / total_area_orders * 100, 1),
        }
        for row in top_areas_rows
    ]

    return {
        "total_orders": total,
        "delivered_orders": delivered_count,
        "success_rate": success_rate,
        "avg_dispatch_seconds": round(avg_dispatch_seconds, 1),
        "total_revenue": total_revenue,
        "period_days": days,
        "trend": trend,
        "top_areas": top_areas,
    }


@router.get("/orders")
async def list_orders(
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _=Depends(require_admin),
):
    query = (
        select(Order, User.full_name.label("customer_name"), Restaurant.name.label("restaurant_name"))
        .join(User, User.id == Order.customer_id)
        .join(Restaurant, Restaurant.id == Order.restaurant_id)
    )
    if status:
        query = query.where(Order.status == status.upper())
    query = query.order_by(Order.placed_at.desc()).offset((page - 1) * per_page).limit(per_page)

    result = await db.execute(query)
    rows = result.all()

    count_q = select(func.count(Order.id))
    if status:
        count_q = count_q.where(Order.status == status.upper())
    total = (await db.execute(count_q)).scalar() or 0

    return {
        "orders": [
            {
                "id": o.id,
                "status": o.status,
                "total": o.total,
                "customer_id": o.customer_id,
                "customer_name": customer_name,
                "restaurant_id": o.restaurant_id,
                "restaurant_name": restaurant_name,
                "rider_id": o.rider_id,
                "is_paid": o.is_paid,
                "placed_at": o.placed_at.isoformat(),
                "dispatch_seconds": (
                    round((o.rider_assigned_at - o.ready_at).total_seconds(), 1)
                    if o.rider_assigned_at and o.ready_at and o.rider_assigned_at > o.ready_at
                    else None
                ),
            }
            for o, customer_name, restaurant_name in rows
        ],
        "total": total,
        "page": page,
        "per_page": per_page,
    }


@router.get("/orders/{order_id}")
async def get_order_detail(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    _=Depends(require_admin),
):
    result = await db.execute(
        select(Order, User.full_name.label("customer_name"), Restaurant.name.label("restaurant_name"))
        .join(User, User.id == Order.customer_id)
        .join(Restaurant, Restaurant.id == Order.restaurant_id)
        .where(Order.id == order_id)
    )
    row = result.first()
    if not row:
        raise HTTPException(404, "Order not found")
    o, customer_name, restaurant_name = row

    # Timeline
    tl_res = await db.execute(
        select(OrderTimeline).where(OrderTimeline.order_id == order_id).order_by(OrderTimeline.created_at)
    )
    timeline = [
        {"status": t.status, "actor_id": t.actor_id, "actor_role": t.actor_role,
         "note": t.note, "timestamp": t.created_at.isoformat()}
        for t in tl_res.scalars().all()
    ]

    # Offer attempts
    offers_res = await db.execute(
        select(Offer, User.full_name.label("rider_name"))
        .join(Rider, Rider.id == Offer.rider_id)
        .join(User, User.id == Rider.user_id)
        .where(Offer.order_id == order_id)
        .order_by(Offer.created_at)
    )
    offers = [
        {"offer_id": of.id, "rider_id": of.rider_id, "rider_name": rn,
         "status": of.status, "expires_at": of.expires_at.isoformat(),
         "created_at": of.created_at.isoformat()}
        for of, rn in offers_res.all()
    ]

    # Payment
    pay_res = await db.execute(
        select(PaymentEvent).where(PaymentEvent.order_id == order_id)
    )
    payments = [
        {"id": p.id, "amount": p.amount, "event_type": p.event_type,
         "flagged_for_refund": p.flagged_for_refund, "created_at": p.created_at.isoformat()}
        for p in pay_res.scalars().all()
    ]

    # Delay reason
    from app.services.delay_service import classify_delay, delay_reason_text
    offer_timeout_count = sum(1 for of in offers if of["status"] == "EXPIRED")  # type: ignore
    delay = classify_delay(o, offer_timeout_count)

    return {
        "order": {
            "id": o.id, "status": o.status, "total": o.total,
            "customer_id": o.customer_id, "customer_name": customer_name,
            "restaurant_id": o.restaurant_id, "restaurant_name": restaurant_name,
            "rider_id": o.rider_id,
            "is_paid": o.is_paid,
            "placed_at": o.placed_at.isoformat(),
            "accepted_at": o.accepted_at.isoformat() if o.accepted_at else None,
            "rider_assigned_at": o.rider_assigned_at.isoformat() if o.rider_assigned_at else None,
            "ready_at": o.ready_at.isoformat() if o.ready_at else None,
            "picked_up_at": o.picked_up_at.isoformat() if o.picked_up_at else None,
            "delivered_at": o.delivered_at.isoformat() if o.delivered_at else None,
            "cancelled_at": o.cancelled_at.isoformat() if o.cancelled_at else None,
            "dispatch_seconds": (
                round((o.rider_assigned_at - o.ready_at).total_seconds(), 1)
                if o.rider_assigned_at and o.ready_at and o.rider_assigned_at > o.ready_at
                else None
            ),
        },
        "timeline": timeline,
        "offer_attempts": offers,
        "payments": payments,
        "delay_reason": delay.value,
        "delay_text": delay_reason_text(delay),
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

    from app.services.location_service import is_rider_online, get_rider_location
    riders_out = []
    for rider, user in rows:
        online = await is_rider_online(rider.id)
        loc = await get_rider_location(rider.id) if online else None
        riders_out.append({
            "id": rider.id,
            "user_id": rider.user_id,
            "name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "capacity": rider.capacity,
            "active_count": rider.active_count,
            "reserved_count": rider.reserved_count,
            "total_deliveries": rider.total_deliveries,
            "rating": round(rider.rating, 2) if rider.rating_count > 0 else None,
            "is_online": online,
            "is_active": rider.is_active,
            "location": loc,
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
                "id": r.id, "name": r.name,
                "user_id": r.user_id, "email": u.email,
                "lat": r.lat, "lng": r.lng,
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
        select(PaymentEvent, Order.status.label("order_status"), User.full_name.label("customer_name"))
        .join(Order, Order.id == PaymentEvent.order_id)
        .join(User, User.id == Order.customer_id)
        .order_by(PaymentEvent.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    rows = result.all()
    total = (await db.execute(select(func.count(PaymentEvent.id)))).scalar() or 0

    return {
        "events": [
            {
                "id": p.id, "order_id": p.order_id,
                "event_type": p.event_type, "amount": p.amount,
                "flagged_for_refund": p.flagged_for_refund,
                "order_status": order_status,
                "customer_name": customer_name,
                "created_at": p.created_at.isoformat(),
            }
            for p, order_status, customer_name in rows
        ],
        "total": total,
    }


@router.get("/analytics")
async def get_analytics(
    days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
    _=Depends(require_admin),
):
    """Delay reason breakdown for ops (M7)."""
    since = datetime.now(timezone.utc) - timedelta(days=days)

    # Count offer timeouts per order, then classify
    orders_res = await db.execute(
        select(Order).where(
            Order.placed_at >= since,
            Order.status.in_(["DELIVERED", "CANCELLED", "PICKED_UP"]),
        )
    )
    orders = orders_res.scalars().all()

    from app.services.delay_service import classify_delay
    from collections import Counter
    reason_counts: Counter = Counter()

    for o in orders:
        # Count expired offers for this order
        exp_res = await db.execute(
            select(func.count(Offer.id)).where(
                Offer.order_id == o.id,
                Offer.status == "EXPIRED",
            )
        )
        exp_count = exp_res.scalar() or 0
        reason = classify_delay(o, offer_timeout_count=exp_count)
        reason_counts[reason.value] += 1

    total_classified = sum(reason_counts.values()) or 1

    return {
        "period_days": days,
        "delay_reasons": [
            {
                "reason": reason,
                "count": count,
                "pct": round(count / total_classified * 100, 1),
            }
            for reason, count in reason_counts.most_common()
        ],
        "total_orders_classified": total_classified,
    }


class SettingsUpdate(BaseModel):
    dispatch_radius_km: Optional[float] = None
    offer_timeout_seconds: Optional[int] = None
    rider_speed_kmh: Optional[float] = None


@router.get("/settings")
async def get_settings(db: AsyncSession = Depends(get_db), _=Depends(require_admin)):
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

    db.add(OrderTimeline(
        order_id=order_id,
        status="CANCELLED",
        actor_id=user.id,
        actor_role="admin",
        note="Admin cancellation",
    ))
    await db.commit()

    from app.services.pubsub import publish_order_event
    await publish_order_event(order_id, {"type": "status_change", "status": "CANCELLED"})
    return {"message": "Order cancelled"}
