from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.rider import Rider
from app.models.user import User
from app.services.location_service import update_rider_location, get_rider_location
from app.services.pubsub import publish_order_event
from app.models.order import Order

router = APIRouter(prefix="/riders", tags=["riders"])


class LocationUpdate(BaseModel):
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


@router.post("/{rider_id}/location")
async def update_location(
    rider_id: str,
    body: LocationUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role not in ("rider", "admin"):
        raise HTTPException(403, "Only riders can update location")

    # Rider may only update their own location
    if user.role == "rider":
        result = await db.execute(select(Rider).where(Rider.user_id == user.id))
        rider = result.scalar_one_or_none()
        if not rider or rider.id != rider_id:
            raise HTTPException(403, "Cannot update another rider's location")
    else:
        result = await db.execute(select(Rider).where(Rider.id == rider_id))
        rider = result.scalar_one_or_none()
        if not rider:
            raise HTTPException(404, "Rider not found")

    await update_rider_location(rider_id, body.lat, body.lng)

    # Publish location event to any tracking SSE subscribers for active orders
    active_orders_result = await db.execute(
        select(Order.id).where(
            Order.rider_id == rider_id,
            Order.status.in_(["ACCEPTED", "READY", "PICKED_UP"]),
        )
    )
    for (order_id,) in active_orders_result.fetchall():
        await publish_order_event(order_id, {
            "type": "location_update",
            "rider_id": rider_id,
            "lat": body.lat,
            "lng": body.lng,
        })

    return {"message": "Location updated"}


@router.get("/{rider_id}/location")
async def get_location(
    rider_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role not in ("admin", "customer", "rider"):
        raise HTTPException(403, "Not authorized")

    loc = await get_rider_location(rider_id)
    if not loc:
        return {"online": False, "location": None}
    return {"online": True, "location": {"lat": loc["lat"], "lng": loc["lng"]}}
