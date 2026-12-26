import asyncio
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.core.database import get_db, AsyncSessionLocal
from app.core.deps import get_current_user
from app.models.order import Order
from app.models.restaurant import Restaurant
from app.models.rider import Rider
from app.models.user import User
from app.services.eta_service import compute_eta
from app.services.location_service import get_rider_location
from app.services.pubsub import subscribe_order_events

router = APIRouter(prefix="/orders", tags=["tracking"])


async def _authorize_tracking(order_id: str, token: str | None, db: AsyncSession) -> Order:
    """Authorize SSE tracking request. Supports Bearer and ?token= query param."""
    from app.core.security import decode_token
    from jose import JWTError

    if not token:
        raise HTTPException(401, "Authentication required")

    try:
        payload = decode_token(token)
        user_id = payload.get("sub")
    except JWTError:
        raise HTTPException(401, "Invalid token")

    order_result = await db.execute(select(Order).where(Order.id == order_id))
    order = order_result.scalar_one_or_none()
    if not order:
        raise HTTPException(404, "Order not found")

    user_result = await db.execute(select(User).where(User.id == user_id))
    user = user_result.scalar_one_or_none()
    if not user:
        raise HTTPException(401, "User not found")

    if user.role == "admin":
        return order

    if user.role == "customer" and order.customer_id == user_id:
        return order

    if user.role == "restaurant":
        rest = await db.execute(
            select(Restaurant).where(Restaurant.user_id == user_id, Restaurant.id == order.restaurant_id)
        )
        if rest.scalar_one_or_none():
            return order

    if user.role == "rider":
        rider = await db.execute(select(Rider).where(Rider.user_id == user_id))
        r = rider.scalar_one_or_none()
        if r and order.rider_id == r.id:
            return order

    raise HTTPException(403, "Not authorized to track this order")


async def _build_snapshot(order: Order, db: AsyncSession) -> dict:
    """Build the initial snapshot event."""
    rider_location = None
    if order.rider_id:
        loc = await get_rider_location(order.rider_id)
        if loc:
            rider_location = {"lat": loc["lat"], "lng": loc["lng"]}

    # Get restaurant location
    rest_result = await db.execute(select(Restaurant).where(Restaurant.id == order.restaurant_id))
    restaurant = rest_result.scalar_one_or_none()

    # Annotate order with restaurant lat/lng for ETA
    if restaurant:
        order.restaurant_lat = restaurant.lat
        order.restaurant_lng = restaurant.lng

    eta = await compute_eta(order)

    return {
        "type": "snapshot",
        "order_id": order.id,
        "status": order.status,
        "rider_id": order.rider_id,
        "rider_location": rider_location,
        "restaurant": {
            "lat": restaurant.lat if restaurant else None,
            "lng": restaurant.lng if restaurant else None,
            "name": restaurant.name if restaurant else None,
        },
        "delivery": {"lat": order.delivery_lat, "lng": order.delivery_lng},
        "eta": eta,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/{order_id}/track")
async def track_order(
    order_id: str,
    request: Request,
    token: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    # Support both Authorization header and ?token= query param
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]

    order = await _authorize_tracking(order_id, token, db)

    async def event_generator():
        # Send initial snapshot
        async with AsyncSessionLocal() as snap_db:
            snap_order_result = await snap_db.execute(select(Order).where(Order.id == order_id))
            snap_order = snap_order_result.scalar_one_or_none()
            if snap_order:
                rest_result = await snap_db.execute(select(Restaurant).where(Restaurant.id == snap_order.restaurant_id))
                rest = rest_result.scalar_one_or_none()
                if rest:
                    snap_order.restaurant_lat = rest.lat
                    snap_order.restaurant_lng = rest.lng
                snapshot = await _build_snapshot(snap_order, snap_db)
                yield {"event": "snapshot", "data": json.dumps(snapshot)}

        # Subscribe to events
        heartbeat_interval = 15  # seconds
        last_heartbeat = asyncio.get_event_loop().time()

        sub_task = None
        event_queue = asyncio.Queue()

        async def _subscribe():
            async for event in subscribe_order_events(order_id):
                await event_queue.put(event)

        sub_task = asyncio.create_task(_subscribe())

        try:
            while True:
                if await request.is_disconnected():
                    break

                try:
                    event = await asyncio.wait_for(event_queue.get(), timeout=1.0)
                    event_type = event.get("type", "event")
                    yield {"event": event_type, "data": json.dumps(event)}

                    # On location update, recompute and send ETA
                    if event_type == "location_update":
                        async with AsyncSessionLocal() as eta_db:
                            o_result = await eta_db.execute(select(Order).where(Order.id == order_id))
                            o = o_result.scalar_one_or_none()
                            if o:
                                rest_res = await eta_db.execute(select(Restaurant).where(Restaurant.id == o.restaurant_id))
                                rest = rest_res.scalar_one_or_none()
                                if rest:
                                    o.restaurant_lat = rest.lat
                                    o.restaurant_lng = rest.lng
                                eta = await compute_eta(o)
                                yield {"event": "eta_update", "data": json.dumps({"type": "eta_update", "eta": eta})}

                    # Terminal state: stop streaming
                    if event.get("status") in ("DELIVERED", "CANCELLED"):
                        break

                except asyncio.TimeoutError:
                    pass

                # Heartbeat
                now = asyncio.get_event_loop().time()
                if now - last_heartbeat >= heartbeat_interval:
                    yield {"event": "heartbeat", "data": json.dumps({"type": "heartbeat", "ts": datetime.now(timezone.utc).isoformat()})}
                    last_heartbeat = now

        finally:
            if sub_task:
                sub_task.cancel()
                try:
                    await sub_task
                except asyncio.CancelledError:
                    pass

    return EventSourceResponse(event_generator())
