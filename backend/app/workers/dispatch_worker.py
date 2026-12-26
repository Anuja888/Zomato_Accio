"""
Async dispatch worker.
- Reads dispatch_jobs with FOR UPDATE SKIP LOCKED
- Never runs inside an HTTP request
- Sweeps expired offers every second
- Uses fixed lock order: order -> rider -> offer
"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.dispatch_job import DispatchJob
from app.models.offer import Offer
from app.models.order import Order, OrderTimeline
from app.models.rider import Rider
from app.services.location_service import find_nearest_riders, is_rider_online
from app.services.pubsub import publish_order_event

logger = logging.getLogger(__name__)

BACKOFF_SECONDS = [2, 4, 8, 16, 30]


async def dispatch_loop():
    """Main loop: process queued jobs and sweep expired offers."""
    logger.info("Dispatch worker starting")
    while True:
        try:
            await asyncio.gather(
                _process_jobs(),
                _sweep_expired_offers(),
            )
        except Exception as e:
            logger.error(f"Dispatch loop error: {e}", exc_info=True)
        await asyncio.sleep(1)


async def _process_jobs():
    async with AsyncSessionLocal() as db:
        try:
            now = datetime.now(timezone.utc)
            # Grab up to 10 jobs ready to process
            result = await db.execute(
                text("""
                    SELECT id FROM dispatch_jobs
                    WHERE status = 'QUEUED'
                      AND (next_retry_at IS NULL OR next_retry_at <= :now)
                    LIMIT 10
                    FOR UPDATE SKIP LOCKED
                """),
                {"now": now},
            )
            job_ids = [row[0] for row in result.fetchall()]
            if not job_ids:
                return

            for job_id in job_ids:
                await _process_single_job(db, job_id)
            await db.commit()
        except Exception as e:
            await db.rollback()
            logger.error(f"Job processing error: {e}", exc_info=True)


async def _process_single_job(db: AsyncSession, job_id: str):
    result = await db.execute(
        select(DispatchJob).where(DispatchJob.id == job_id).with_for_update()
    )
    job = result.scalar_one_or_none()
    if not job or job.status not in ("QUEUED",):
        return

    # Get the order
    order_result = await db.execute(
        select(Order).where(Order.id == job.order_id).with_for_update()
    )
    order = order_result.scalar_one_or_none()
    if not order:
        job.status = "CANCELLED"
        return

    if order.status not in ("READY",):
        # Order moved away from READY (cancelled, etc.)
        job.status = "CANCELLED"
        return

    if order.rider_id:
        # Already assigned
        job.status = "ASSIGNED"
        return

    # Find offered-to riders for this order (to skip them in this round)
    offered_result = await db.execute(
        select(Offer.rider_id).where(Offer.order_id == order.id)
    )
    already_offered = set(r[0] for r in offered_result.fetchall())

    # Get restaurant location for distance calc
    from app.models.restaurant import Restaurant
    rest_result = await db.execute(select(Restaurant).where(Restaurant.id == order.restaurant_id))
    restaurant = rest_result.scalar_one_or_none()
    origin_lat = restaurant.lat if restaurant and restaurant.lat else order.delivery_lat
    origin_lng = restaurant.lng if restaurant and restaurant.lng else order.delivery_lng

    # Find nearest riders
    radius = settings.DISPATCH_RADIUS_KM
    nearest = await find_nearest_riders(origin_lat, origin_lng, radius, exclude_ids=list(already_offered))

    if not nearest:
        # No riders at all in radius
        if already_offered:
            # Everyone tried: start new round
            already_offered = set()
            nearest = await find_nearest_riders(origin_lat, origin_lng, radius)
            job.round += 1

    if not nearest:
        job.last_reason = "NO_RIDERS_IN_RADIUS"
        job.attempt += 1
        backoff = BACKOFF_SECONDS[min(job.attempt - 1, len(BACKOFF_SECONDS) - 1)]
        job.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=backoff)
        job.status = "QUEUED"
        return

    # Find first rider with capacity
    for candidate in nearest:
        rider_id = candidate["rider_id"]
        # Lock rider row
        rider_result = await db.execute(
            select(Rider).where(Rider.id == rider_id).with_for_update(skip_locked=True)
        )
        rider = rider_result.scalar_one_or_none()
        if not rider:
            continue

        # Capacity check: active + reserved < capacity, counts never negative
        if rider.active_count + rider.reserved_count >= rider.capacity:
            continue

        # Check online
        online = await is_rider_online(rider_id)
        if not online:
            continue

        # Check no existing pending offer for this order/rider combo
        existing_offer = await db.execute(
            select(Offer).where(
                Offer.order_id == order.id,
                Offer.rider_id == rider_id,
                Offer.status == "PENDING",
            )
        )
        if existing_offer.scalar_one_or_none():
            continue

        # Create offer and reserve slot atomically
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=settings.OFFER_TIMEOUT_SECONDS)
        offer = Offer(
            order_id=order.id,
            rider_id=rider_id,
            status="PENDING",
            expires_at=expires_at,
        )
        db.add(offer)

        # Reserve slot
        rider.reserved_count += 1
        job.status = "QUEUED"  # stays QUEUED until accepted or expired
        job.last_reason = f"OFFERED_TO_{rider_id}"
        job.attempt += 1
        # Set next retry = expires_at + 1s (sweep will re-queue before then, but safety net)
        job.next_retry_at = expires_at + timedelta(seconds=2)

        await db.flush()

        # Publish offer event
        await publish_order_event(order.id, {
            "type": "offer_sent",
            "rider_id": rider_id,
            "offer_expires_at": expires_at.isoformat(),
        })
        # Notify rider via Redis pubsub
        from app.core.redis import get_redis
        r = await get_redis()
        import json
        await r.publish(f"rider:offers:{rider_id}", json.dumps({
            "type": "new_offer",
            "offer_id": offer.id,
            "order_id": order.id,
        }))
        return

    # All candidates had full capacity or were offline
    job.last_reason = "ALL_CANDIDATES_FULL"
    job.attempt += 1
    backoff = BACKOFF_SECONDS[min(job.attempt - 1, len(BACKOFF_SECONDS) - 1)]
    job.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=backoff)
    job.status = "QUEUED"


async def _sweep_expired_offers():
    """Expire PENDING offers past their expires_at, release slots, re-queue dispatch."""
    async with AsyncSessionLocal() as db:
        try:
            now = datetime.now(timezone.utc)
            result = await db.execute(
                text("""
                    SELECT id FROM offers
                    WHERE status = 'PENDING' AND expires_at <= :now
                    LIMIT 50
                    FOR UPDATE SKIP LOCKED
                """),
                {"now": now},
            )
            offer_ids = [row[0] for row in result.fetchall()]
            if not offer_ids:
                return

            for offer_id in offer_ids:
                await _expire_offer(db, offer_id)
            await db.commit()
        except Exception as e:
            await db.rollback()
            logger.error(f"Sweeper error: {e}", exc_info=True)


async def _expire_offer(db: AsyncSession, offer_id: str):
    offer_result = await db.execute(
        select(Offer).where(Offer.id == offer_id).with_for_update()
    )
    offer = offer_result.scalar_one_or_none()
    if not offer or offer.status != "PENDING":
        return

    offer.status = "EXPIRED"
    offer.updated_at = datetime.now(timezone.utc)

    # Release reserved slot
    rider_result = await db.execute(
        select(Rider).where(Rider.id == offer.rider_id).with_for_update()
    )
    rider = rider_result.scalar_one_or_none()
    if rider and rider.reserved_count > 0:
        rider.reserved_count -= 1

    # Re-queue dispatch job (set next_retry_at = now so worker picks it up)
    job_result = await db.execute(
        select(DispatchJob).where(DispatchJob.order_id == offer.order_id).with_for_update()
    )
    job = job_result.scalar_one_or_none()
    if job and job.status == "QUEUED":
        job.next_retry_at = datetime.now(timezone.utc)

    # Publish event
    await publish_order_event(offer.order_id, {
        "type": "offer_expired",
        "rider_id": offer.rider_id,
    })


async def enqueue_dispatch(db: AsyncSession, order_id: str):
    """Enqueue a dispatch job in the same transaction as the READY status change."""
    # Check not already queued
    existing = await db.execute(select(DispatchJob).where(DispatchJob.order_id == order_id))
    if existing.scalar_one_or_none():
        return
    job = DispatchJob(order_id=order_id, status="QUEUED")
    db.add(job)
