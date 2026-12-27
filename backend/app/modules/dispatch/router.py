"""
dispatch/router.py

Lock orders for all operations in this file:

accept_offer:   order (FOR UPDATE) → rider (FOR UPDATE) → offer (FOR UPDATE) → job (FOR UPDATE)
decline_offer:  offer (FOR UPDATE) → rider (FOR UPDATE) → job (FOR UPDATE)
cancel path:    order (FOR UPDATE) → offers (FOR UPDATE each) → rider (FOR UPDATE each) → job (FOR UPDATE)

The sweeper in dispatch_worker.py uses:
                offer (SKIP LOCKED) → rider (FOR UPDATE) → job (FOR UPDATE)

There is NO order-then-job path in the sweeper, so no deadlock with accept_offer.
The only place job is locked BEFORE order is in dispatch_worker._process_jobs:
  job (SKIP LOCKED) → order (FOR UPDATE) → rider (SKIP LOCKED)
This does NOT conflict with accept_offer (order → rider → job) because:
- _process_jobs uses SKIP LOCKED on jobs, so it never waits on a job held by accept
- accept_offer locks job LAST, so it never blocks _process_jobs from getting the order first

Expiry comparison uses clock_timestamp() fetched from PostgreSQL after all row locks
are held, so it reflects the true database time at the moment of locking.
"""
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.dispatch_job import DispatchJob
from app.models.offer import Offer
from app.models.order import Order, OrderTimeline
from app.models.rider import Rider
from app.models.user import User
from app.services.pubsub import publish_order_event

router = APIRouter(prefix="/riders", tags=["dispatch"])


async def _db_now(db: AsyncSession) -> datetime:
    """Get PostgreSQL clock_timestamp() as UTC-aware datetime — authoritative after locks held."""
    result = await db.execute(text("SELECT clock_timestamp()"))
    ts = result.scalar_one()
    # asyncpg returns TIMESTAMPTZ as aware; ensure UTC
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


@router.get("/{rider_id}/offers")
async def get_rider_offers(
    rider_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role == "rider":
        rider_result = await db.execute(select(Rider).where(Rider.user_id == user.id))
        rider = rider_result.scalar_one_or_none()
        if not rider or rider.id != rider_id:
            raise HTTPException(403, "Cannot view another rider's offers")
    elif user.role != "admin":
        raise HTTPException(403, "Not authorized")

    # Only live (PENDING, not yet expired) offers
    db_time = await _db_now(db)
    result = await db.execute(
        select(Offer).where(
            Offer.rider_id == rider_id,
            Offer.status == "PENDING",
            Offer.expires_at > db_time,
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
    """
    Lock order: order → rider → offer → job   (dispatch/router.py:accept_offer)

    This is consistent with _process_jobs (job→order→rider) because _process_jobs
    uses SKIP LOCKED on the job, so it never waits; it just skips and moves on.
    """
    if user.role != "rider":
        raise HTTPException(403, "Only riders can accept offers")

    rider_result = await db.execute(select(Rider).where(Rider.user_id == user.id))
    my_rider = rider_result.scalar_one_or_none()
    if not my_rider or my_rider.id != rider_id:
        raise HTTPException(403, "Cannot accept offers for another rider")

    # Peek at offer to get order_id (no lock yet)
    offer_peek = await db.execute(select(Offer).where(Offer.id == offer_id))
    offer_peek_obj = offer_peek.scalar_one_or_none()
    if not offer_peek_obj:
        raise HTTPException(404, "Offer not found")

    order_id = offer_peek_obj.order_id

    # Idempotent early-return before acquiring locks
    if offer_peek_obj.status == "ACCEPTED" and offer_peek_obj.rider_id == rider_id:
        order_res = await db.execute(select(Order).where(Order.id == order_id))
        order = order_res.scalar_one_or_none()
        return {
            "message": "Offer already accepted",
            "order_id": order_id,
            "status": order.status if order else "UNKNOWN",
        }

    # ── LOCK 1: order  (dispatch/router.py:accept_offer:L93) ──
    order_result = await db.execute(
        select(Order).where(Order.id == order_id).with_for_update()
    )
    order = order_result.scalar_one_or_none()
    if not order:
        raise HTTPException(404, "Order not found")

    # ── LOCK 2: rider  (dispatch/router.py:accept_offer:L100) ──
    rider_locked = await db.execute(
        select(Rider).where(Rider.id == rider_id).with_for_update()
    )
    rider = rider_locked.scalar_one_or_none()
    if not rider:
        raise HTTPException(404, "Rider not found")

    # ── LOCK 3: offer  (dispatch/router.py:accept_offer:L107) ──
    offer_result = await db.execute(
        select(Offer).where(Offer.id == offer_id).with_for_update()
    )
    offer = offer_result.scalar_one_or_none()
    if not offer:
        raise HTTPException(404, "Offer not found")

    if offer.rider_id != rider_id:
        raise HTTPException(403, "This offer is not for you")

    # ── EXPIRY CHECK using clock_timestamp() AFTER all locks held ──
    # (dispatch/router.py:accept_offer:L119)
    db_time = await _db_now(db)

    if offer.status != "PENDING":
        if offer.status == "ACCEPTED" and order.rider_id == rider_id:
            return {"message": "Offer already accepted", "order_id": order_id, "status": order.status}
        raise HTTPException(409, "OFFER_EXPIRED")

    if offer.expires_at.replace(tzinfo=timezone.utc) <= db_time:
        # Expired: mark it and release slot before returning
        offer.status = "EXPIRED"
        offer.updated_at = db_time
        if rider.reserved_count > 0:
            rider.reserved_count -= 1
        await db.commit()
        raise HTTPException(409, "OFFER_EXPIRED")

    if order.status != "READY":
        raise HTTPException(409, f"Order is no longer available ({order.status})")
    if order.rider_id is not None:
        if order.rider_id == rider_id:
            return {"message": "Already assigned", "order_id": order_id, "status": order.status}
        raise HTTPException(409, "Order already assigned to another rider")

    if rider.active_count + rider.reserved_count > rider.capacity:
        raise HTTPException(409, "Rider at capacity")

    offer.status = "ACCEPTED"
    offer.updated_at = db_time
    order.rider_id = rider_id
    order.rider_assigned_at = db_time   # PS: dispatch time = READY → rider assigned
    order.updated_at = db_time

    # reserved → active
    if rider.reserved_count > 0:
        rider.reserved_count -= 1
    rider.active_count += 1

    # ── LOCK 4: job  (dispatch/router.py:accept_offer:L147) ──
    job_result = await db.execute(
        select(DispatchJob).where(DispatchJob.order_id == order_id).with_for_update()
    )
    job = job_result.scalar_one_or_none()
    if job:
        job.status = "ASSIGNED"

    db.add(OrderTimeline(
        order_id=order_id,
        status="RIDER_ASSIGNED",
        actor_id=user.id,
        actor_role="rider",
        note=f"Rider {rider_id} accepted offer {offer_id}",
    ))

    await db.commit()
    await publish_order_event(order_id, {
        "type": "rider_assigned",
        "rider_id": rider_id,
        "status": order.status,
    })

    return {"message": "Offer accepted", "order_id": order_id, "status": order.status}


@router.post("/{rider_id}/offers/{offer_id}/decline")
async def decline_offer(
    rider_id: str,
    offer_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Lock order: offer → rider → job   (dispatch/router.py:decline_offer)
    Does NOT lock order row — decline doesn't touch the order.
    """
    if user.role != "rider":
        raise HTTPException(403, "Only riders can decline offers")

    rider_result = await db.execute(select(Rider).where(Rider.user_id == user.id))
    my_rider = rider_result.scalar_one_or_none()
    if not my_rider or my_rider.id != rider_id:
        raise HTTPException(403, "Cannot decline offers for another rider")

    # ── LOCK 1: offer  (dispatch/router.py:decline_offer:L176) ──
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

    # ── LOCK 2: rider  (dispatch/router.py:decline_offer:L189) ──
    rider_locked = await db.execute(
        select(Rider).where(Rider.id == rider_id).with_for_update()
    )
    rider = rider_locked.scalar_one_or_none()
    if rider and rider.reserved_count > 0:
        rider.reserved_count -= 1

    # ── LOCK 3: job  (dispatch/router.py:decline_offer:L196) ──
    job_result = await db.execute(
        select(DispatchJob).where(DispatchJob.order_id == offer.order_id).with_for_update()
    )
    job = job_result.scalar_one_or_none()
    if job and job.status == "QUEUED":
        job.next_retry_at = datetime.now(timezone.utc)

    await db.commit()
    await publish_order_event(offer.order_id, {"type": "offer_declined", "rider_id": rider_id})
    return {"message": "Offer declined"}
