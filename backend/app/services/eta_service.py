"""ETA computation service."""
from datetime import datetime, timezone
from haversine import haversine, Unit
from app.services.location_service import get_rider_location

ROAD_FACTOR = 1.4
RIDER_SPEED_KMH = 30.0
PREP_TIME_MINUTES = 15
BATCH_STOP_PENALTY_MINUTES = 3


async def compute_eta(order) -> dict:
    """
    Returns {eta_minutes: float, distance_km: float, breakdown: dict}
    order must have: id, status, rider_id, delivery_lat, delivery_lng,
                     restaurant_lat, restaurant_lng, accepted_at, is_batched
    """
    now = datetime.now(timezone.utc)

    rider_loc = None
    if order.rider_id:
        rider_loc = await get_rider_location(order.rider_id)

    # If no rider yet, estimate from restaurant
    if rider_loc:
        origin = (rider_loc["lat"], rider_loc["lng"])
    else:
        origin = (getattr(order, 'restaurant_lat', None), getattr(order, 'restaurant_lng', None))
        if not origin[0]:
            return {"eta_minutes": None, "distance_km": None, "breakdown": {}}

    dest = (order.delivery_lat, order.delivery_lng)
    straight_km = haversine(origin, dest, unit=Unit.KILOMETERS)
    travel_minutes = (straight_km * ROAD_FACTOR / RIDER_SPEED_KMH) * 60

    # Add prep time if not yet picked up
    prep_remaining = 0.0
    if order.status in ("PLACED", "ACCEPTED") and order.accepted_at:
        expected_ready = order.accepted_at.replace(tzinfo=timezone.utc) if order.accepted_at.tzinfo is None else order.accepted_at
        expected_ready_ts = expected_ready.timestamp() + (PREP_TIME_MINUTES * 60)
        prep_remaining = max(0, (expected_ready_ts - now.timestamp()) / 60)
    elif order.status in ("PLACED",):
        prep_remaining = float(PREP_TIME_MINUTES)

    # Batch penalty
    batch_penalty = BATCH_STOP_PENALTY_MINUTES if order.is_batched else 0

    total = travel_minutes + prep_remaining + batch_penalty

    return {
        "eta_minutes": round(total, 1),
        "distance_km": round(straight_km, 2),
        "breakdown": {
            "travel_minutes": round(travel_minutes, 1),
            "prep_remaining_minutes": round(prep_remaining, 1),
            "batch_penalty_minutes": batch_penalty,
        },
    }
