"""
Async dispatch worker.
- Reads dispatch_jobs with FOR UPDATE SKIP LOCKED (PostgreSQL only)
- Never runs inside an HTTP request
- Sweeps expired offers every second
- Lock order: job → order → rider(SKIP LOCKED) → offer
  (never: order → job, which would deadlock with cancel path)
"""
import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text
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
    """
    Lock order: dispatch_jobs (SKIP LOCKED) → order (FOR UPDATE) → rider (SKIP LOCKED)
    dispatch_worker.py:_process_jobs  — grabs job first, then order, then rider
    """
    async with AsyncSessionLocal() as db:
        try:
            now = datetime.now(timezone.utc)
            # dispatch_worker.py:52  — FOR UPDATE SKIP LOCKED on dispatch_jobs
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
    # dispatch_worker.py:72 — re-lock job row
    result = await db.execute(
        select(DispatchJob).where(DispatchJob.id == job_id).with_for_update()
    )
    job = result.scalar_one_or_none()
    if not job or job.status != "QUEUED":
        return

    # dispatch_worker.py:79 — lock order row
    order_result = await db.execute(
        select(Order).where(Order.id == job.order_id).with_for_update()
    )
    order = order_result.scalar_one_or_none()
    if not order:
        job.status = "CANCELLED"
        return

    if order.status != "READY":
        job.status = "CANCELLED"
        return

    if order.rider_id:
        job.status = "ASSIGNED"
        return

    offered_result = await db.execute(
        select(Offer.rider_id).where(Offer.order_id == order.id)
    )
    already_offered = set(r[0] for r in offered_result.fetchall())

    from app.models.restaurant import Restaurant
    rest_result = await db.execute(select(Restaurant).where(Restaurant.id == order.restaurant_id))
    restaurant = rest_result.scalar_one_or_none()
    origin_lat = restaurant.lat if restaurant and restaurant.lat else order.delivery_lat
    origin_lng = restaurant.lng if restaurant and restaurant.lng else order.delivery_lng

    radius = settings.DISPATCH_RADIUS_KM
    nearest = await find_nearest_riders(origin_lat, origin_lng, radius, exclude_ids=list(already_offered))

    if not nearest and already_offered:
        already_offered = set()
        nearest = await find_nearest_riders(origin_lat, origin_lng, radius)
        job.round += 1

    if not nearest:
        job.last_reason = "NO_RIDERS_IN_RADIUS"
        job.attempt += 1
        backoff = BACKOFF_SECONDS[min(job.attempt - 1, len(BACKOFF_SECONDS) - 1)]
        job.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=backoff)
        return

    for candidate in nearest:
        rider_id = candidate["rider_id"]
        # dispatch_worker.py:116 — lock rider with SKIP LOCKED (non-blocking)
        rider_result = await db.execute(
            select(Rider).where(Rider.id == rider_id).with_for_update(skip_locked=True)
        )
        rider = rider_result.scalar_one_or_none()
        if not rider:
            continue

        if rider.active_count + rider.reserved_count >= rider.capacity:
            continue

        online = await is_rider_online(rider_id)
        if not online:
            continue

        existing_offer = await db.execute(
            select(Offer).where(
                Offer.order_id == order.id,
                Offer.rider_id == rider_id,
                Offer.status == "PENDING",
            )
        )
        if existing_offer.scalar_one_or_none():
            continue

        expires_at = datetime.now(timezone.utc) + timedelta(seconds=settings.OFFER_TIMEOUT_SECONDS)
        offer = Offer(
            order_id=order.id,
            rider_id=rider_id,
            status="PENDING",
            expires_at=expires_at,
        )
        db.add(offer)
        rider.reserved_count += 1
        job.last_reason = f"OFFERED_TO_{rider_id}"
        job.attempt += 1
        job.next_retry_at = expires_at + timedelta(seconds=2)
        await db.flush()

        await publish_order_event(order.id, {
            "type": "offer_sent",
            "rider_id": rider_id,
            "offer_expires_at": expires_at.isoformat(),
        })
        from app.core.redis import get_redis
        r = await get_redis()
        await r.publish(f"rider:offers:{rider_id}", json.dumps({
            "type": "new_offer",
            "offer_id": offer.id,
            "order_id": order.id,
        }))
        return

    job.last_reason = "ALL_CANDIDATES_FULL"
    job.attempt += 1
    backoff = BACKOFF_SECONDS[min(job.attempt - 1, len(BACKOFF_SECONDS) - 1)]
    job.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=backoff)


async def _sweep_expired_offers():
    """
    Lock order: offers (SKIP LOCKED) → rider (FOR UPDATE) → dispatch_job (FOR UPDATE)
    dispatch_worker.py:_sweep_expired_offers
    """
    async with AsyncSessionLocal() as db:
        try:
            now = datetime.now(timezone.utc)
            # dispatch_worker.py:166 — SKIP LOCKED on offers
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
    # dispatch_worker.py:186 — lock offer row
    offer_result = await db.execute(
        select(Offer).where(Offer.id == offer_id).with_for_update()
    )
    offer = offer_result.scalar_one_or_none()
    if not offer or offer.status != "PENDING":
        return

    offer.status = "EXPIRED"
    offer.updated_at = datetime.now(timezone.utc)

    # dispatch_worker.py:195 — lock rider row
    rider_result = await db.execute(
        select(Rider).where(Rider.id == offer.rider_id).with_for_update()
    )
    rider = rider_result.scalar_one_or_none()
    if rider and rider.reserved_count > 0:
        rider.reserved_count -= 1

    # dispatch_worker.py:202 — lock job row
    job_result = await db.execute(
        select(DispatchJob).where(DispatchJob.order_id == offer.order_id).with_for_update()
    )
    job = job_result.scalar_one_or_none()
    if job and job.status == "QUEUED":
        job.next_retry_at = datetime.now(timezone.utc)

    await publish_order_event(offer.order_id, {
        "type": "offer_expired",
        "rider_id": offer.rider_id,
    })


async def enqueue_dispatch(db: AsyncSession, order_id: str):
    """Called inside the READY transition transaction. Same TX → no extra lock needed."""
    existing = await db.execute(select(DispatchJob).where(DispatchJob.order_id == order_id))
    if existing.scalar_one_or_none():
        return
    job = DispatchJob(order_id=order_id, status="QUEUED")
    db.add(job)
