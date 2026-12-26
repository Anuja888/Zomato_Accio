import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timezone

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.offer import Offer
from app.models.order import Order, OrderTimeline
from app.models.rider import Rider
from app.models.user import User
from app.services.pubsub import publish_order_event

router = APIRouter(prefix="/riders", tags=["dispatch"])


@router.get("/{rider_id}/offers")
async def get_rider_offers(
    rider_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    # Auth: rider can see their own, admin can see any
    if user.role == "rider":
        rider_result = await db.execute(select(Rider).where(Rider.user_id == user.id))
        rider = rider_result.scalar_one_or_none()
        if not rider or rider.id != rider_id:
            raise HTTPException(403, "Cannot view another rider's offers")
    elif user.role != "admin":
        raise HTTPException(403, "Not authorized")

    # Only live (PENDING) offers
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(Offer).where(
            Offer.rider_id == rider_id,
            Offer.status == "PENDING",
            Offer.expires_at > now,
        )
    )
    offers = result.scalars().all()
    return {
        "offers": [
            {"offer_id": o.id, "order_id": o.order_id, "expires_at": o.expires_at.isoformat()}
            for o in offers
        ]
    }


@router.post("/{rider_id}/offers/{offer_id}/accept")
async def accept_offer(
    rider_id: str,
    offer_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role != "rider":
        raise HTTPException(403, "Only riders can accept offers")

    # Verify identity
    rider_result = await db.execute(select(Rider).where(Rider.user_id == user.id))
    my_rider = rider_result.scalar_one_or_none()
    if not my_rider or my_rider.id != rider_id:
        raise HTTPException(403, "Cannot accept offers for another rider")

    # Fixed lock order: order -> rider -> offer
    # First get the offer to find the order_id (read without lock)
    offer_peek = await db.execute(select(Offer).where(Offer.id == offer_id))
    offer_peek_obj = offer_peek.scalar_one_or_none()
    if not offer_peek_obj:
        raise HTTPException(404, "Offer not found")

    order_id = offer_peek_obj.order_id

    # Idempotent: if already accepted by this rider, return current state
    if offer_peek_obj.status == "ACCEPTED" and offer_peek_obj.rider_id == rider_id:
        order_result = await db.execute(select(Order).where(Order.id == order_id))
        order = order_result.scalar_one_or_none()
        return {"message": "Offer already accepted", "order_id": order_id, "rider_assigned": True, "status": order.status if order else "UNKNOWN"}

    # Lock in fixed order: order -> rider -> offer
    order_result = await db.execute(
        select(Order).where(Order.id == order_id).with_for_update()
    )
    order = order_result.scalar_one_or_none()
    if not order:
        raise HTTPException(404, "Order not found")

    rider_locked = await db.execute(
        select(Rider).where(Rider.id == rider_id).with_for_update()
    )
    rider = rider_locked.scalar_one_or_none()
    if not rider:
        raise HTTPException(404, "Rider not found")

    offer_result = await db.execute(
        select(Offer).where(Offer.id == offer_id).with_for_update()
    )
    offer = offer_result.scalar_one_or_none()
    if not offer:
        raise HTTPException(404, "Offer not found")

    # Validate: offer must belong to this rider
    if offer.rider_id != rider_id:
        raise HTTPException(403, "This offer is not for you")

    # Check offer is still PENDING and not expired (after locks held)
    if offer.status != "PENDING":
        if offer.status == "ACCEPTED" and order.rider_id == rider_id:
            return {"message": "Offer already accepted", "order_id": order_id, "status": order.status}
        raise HTTPException(409, "OFFER_EXPIRED")

    if offer.expires_at.replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc):
        offer.status = "EXPIRED"
        await db.commit()
        raise HTTPException(409, "OFFER_EXPIRED")

    # Order must still be in READY (not cancelled, not already assigned)
    if order.status != "READY":
        raise HTTPException(409, f"Order is no longer available ({order.status})")
    if order.rider_id is not None:
        if order.rider_id == rider_id:
            return {"message": "Already assigned", "order_id": order_id, "status": order.status}
        raise HTTPException(409, "Order already assigned to another rider")

    # Capacity check
    if rider.active_count + rider.reserved_count > rider.capacity:
        raise HTTPException(409, "Rider at capacity")

    # Accept: assign rider, keep order at READY (rider picks up → PICKED_UP separately)
    offer.status = "ACCEPTED"
    offer.updated_at = datetime.now(timezone.utc)

    order.rider_id = rider_id
    # Order stays READY — the state machine READY→PICKED_UP is the rider's next action
    order.updated_at = datetime.now(timezone.utc)

    # reserved -> active slot
    if rider.reserved_count > 0:
        rider.reserved_count -= 1
    rider.active_count += 1

    # Update dispatch job
    from app.models.dispatch_job import DispatchJob
    job_result = await db.execute(
        select(DispatchJob).where(DispatchJob.order_id == order_id).with_for_update()
    )
    job = job_result.scalar_one_or_none()
    if job:
        job.status = "ASSIGNED"

    # Timeline
    timeline = OrderTimeline(
        order_id=order_id,
        status="RIDER_ASSIGNED",
        actor_id=user.id,
        actor_role="rider",
        note=f"Rider {rider_id} accepted offer {offer_id}",
    )
    db.add(timeline)

    await db.commit()

    await publish_order_event(order_id, {"type": "rider_assigned", "rider_id": rider_id, "status": order.status})

    return {"message": "Offer accepted", "order_id": order_id, "status": order.status}


@router.post("/{rider_id}/offers/{offer_id}/decline")
async def decline_offer(
    rider_id: str,
    offer_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role != "rider":
        raise HTTPException(403, "Only riders can decline offers")

    rider_result = await db.execute(select(Rider).where(Rider.user_id == user.id))
    my_rider = rider_result.scalar_one_or_none()
    if not my_rider or my_rider.id != rider_id:
        raise HTTPException(403, "Cannot decline offers for another rider")

    # Lock offer
    offer_result = await db.execute(
        select(Offer).where(Offer.id == offer_id).with_for_update()
    )
    offer = offer_result.scalar_one_or_none()
    if not offer:
        raise HTTPException(404, "Offer not found")
    if offer.rider_id != rider_id:
        raise HTTPException(403, "Not your offer")
    if offer.status != "PENDING":
        return {"message": "Offer already resolved", "status": offer.status}

    offer.status = "DECLINED"
    offer.updated_at = datetime.now(timezone.utc)

    # Release reserved slot
    rider_locked = await db.execute(
        select(Rider).where(Rider.id == rider_id).with_for_update()
    )
    rider = rider_locked.scalar_one_or_none()
    if rider and rider.reserved_count > 0:
        rider.reserved_count -= 1

    # Re-queue dispatch immediately
    from app.models.dispatch_job import DispatchJob
    job_result = await db.execute(
        select(DispatchJob).where(DispatchJob.order_id == offer.order_id).with_for_update()
    )
    job = job_result.scalar_one_or_none()
    if job and job.status == "QUEUED":
        job.next_retry_at = datetime.now(timezone.utc)

    await db.commit()

    await publish_order_event(offer.order_id, {"type": "offer_declined", "rider_id": rider_id})

    return {"message": "Offer declined"}
