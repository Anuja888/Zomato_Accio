"""Delay reason classification — computed entirely in code."""
from datetime import datetime, timezone
from enum import Enum


class DelayReason(str, Enum):
    AWAITING_PAYMENT = "AWAITING_PAYMENT"
    ACCEPT_DELAY = "ACCEPT_DELAY"
    PREP_DELAY = "PREP_DELAY"
    NO_RIDER = "NO_RIDER"
    OFFER_TIMEOUTS = "OFFER_TIMEOUTS"
    TRAVEL_DELAY = "TRAVEL_DELAY"
    ON_TIME = "ON_TIME"


ACCEPT_THRESHOLD_MINUTES = 10
PREP_THRESHOLD_MINUTES = 20
OFFER_TIMEOUT_THRESHOLD = 3  # number of offer timeouts before flagging


def classify_delay(order, offer_timeout_count: int = 0, eta_minutes: float = None) -> DelayReason:
    now = datetime.now(timezone.utc)

    if not order.is_paid:
        return DelayReason.AWAITING_PAYMENT

    placed = order.placed_at
    if placed.tzinfo is None:
        placed = placed.replace(tzinfo=timezone.utc)

    if order.status == "PLACED":
        elapsed = (now - placed).total_seconds() / 60
        if elapsed > ACCEPT_THRESHOLD_MINUTES:
            return DelayReason.ACCEPT_DELAY
        return DelayReason.ON_TIME

    if order.status in ("ACCEPTED", "READY"):
        if not order.rider_id and order.status == "ACCEPTED":
            if offer_timeout_count >= OFFER_TIMEOUT_THRESHOLD:
                return DelayReason.OFFER_TIMEOUTS
            return DelayReason.NO_RIDER

        if order.accepted_at:
            accepted = order.accepted_at
            if accepted.tzinfo is None:
                accepted = accepted.replace(tzinfo=timezone.utc)
            prep_elapsed = (now - accepted).total_seconds() / 60
            if prep_elapsed > PREP_THRESHOLD_MINUTES:
                return DelayReason.PREP_DELAY

    if order.status == "PICKED_UP" and eta_minutes and eta_minutes > 30:
        return DelayReason.TRAVEL_DELAY

    return DelayReason.ON_TIME


def delay_reason_text(reason: DelayReason) -> str:
    messages = {
        DelayReason.AWAITING_PAYMENT: "Order is awaiting payment confirmation.",
        DelayReason.ACCEPT_DELAY: "Restaurant has not yet accepted the order.",
        DelayReason.PREP_DELAY: "Food preparation is taking longer than expected.",
        DelayReason.NO_RIDER: "We are finding an available rider for your order.",
        DelayReason.OFFER_TIMEOUTS: "Multiple riders were unavailable; we are still searching.",
        DelayReason.TRAVEL_DELAY: "High demand in your area is causing travel delays.",
        DelayReason.ON_TIME: "Your order is on track.",
    }
    return messages.get(reason, "Status unknown.")
