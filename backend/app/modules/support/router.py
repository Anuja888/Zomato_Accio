import json
import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.config import settings
from app.models.order import Order, OrderTimeline
from app.models.rider import Rider
from app.models.user import User
from app.services.eta_service import compute_eta
from app.services.delay_service import classify_delay, delay_reason_text
from app.services.location_service import get_rider_location
from app.models.restaurant import Restaurant

router = APIRouter(prefix="/support", tags=["support"])
logger = logging.getLogger(__name__)


class SupportRequest(BaseModel):
    question: str
    order_id: Optional[str] = None


# --- Tool implementations (read-only, caller-scoped) ---

async def tool_get_order(order_id: str, user_id: str, db: AsyncSession) -> dict:
    result = await db.execute(select(Order).where(Order.id == order_id, Order.customer_id == user_id))
    order = result.scalar_one_or_none()
    if not order:
        return {"error": "Order not found or not yours"}
    return {
        "order_id": order.id,
        "status": order.status,
        "total": order.total,
        "is_paid": order.is_paid,
        "placed_at": order.placed_at.isoformat(),
        "accepted_at": order.accepted_at.isoformat() if order.accepted_at else None,
        "ready_at": order.ready_at.isoformat() if order.ready_at else None,
        "picked_up_at": order.picked_up_at.isoformat() if order.picked_up_at else None,
        "delivered_at": order.delivered_at.isoformat() if order.delivered_at else None,
        "cancelled_at": order.cancelled_at.isoformat() if order.cancelled_at else None,
        "rider_id": order.rider_id,
    }


async def tool_get_order_timeline(order_id: str, user_id: str, db: AsyncSession) -> dict:
    result = await db.execute(
        select(Order.id).where(Order.id == order_id, Order.customer_id == user_id)
    )
    if not result.scalar_one_or_none():
        return {"error": "Order not found or not yours"}

    tl = await db.execute(
        select(OrderTimeline).where(OrderTimeline.order_id == order_id).order_by(OrderTimeline.created_at)
    )
    events = tl.scalars().all()
    return {
        "timeline": [
            {"status": e.status, "timestamp": e.created_at.isoformat(), "note": e.note}
            for e in events
        ]
    }


async def tool_get_rider_position(rider_id: str) -> dict:
    loc = await get_rider_location(rider_id)
    if not loc:
        return {"error": "Rider location not available"}
    return {"lat": loc["lat"], "lng": loc["lng"], "last_seen": loc["ts"]}


async def tool_get_eta(order_id: str, user_id: str, db: AsyncSession) -> dict:
    result = await db.execute(select(Order).where(Order.id == order_id, Order.customer_id == user_id))
    order = result.scalar_one_or_none()
    if not order:
        return {"error": "Order not found"}

    rest_result = await db.execute(select(Restaurant).where(Restaurant.id == order.restaurant_id))
    rest = rest_result.scalar_one_or_none()
    if rest:
        order.restaurant_lat = rest.lat
        order.restaurant_lng = rest.lng

    return await compute_eta(order)


async def _get_offer_timeout_count(order_id: str, db: AsyncSession) -> int:
    from app.models.offer import Offer
    result = await db.execute(
        select(Offer).where(Offer.order_id == order_id, Offer.status == "EXPIRED")
    )
    return len(result.scalars().all())


async def _answer_from_data(question: str, order_id: str, user_id: str, db: AsyncSession) -> str:
    """Generate answer from tool data without LLM (fallback)."""
    order_data = await tool_get_order(order_id, user_id, db)
    if "error" in order_data:
        return f"I couldn't find that order. {order_data['error']}"

    eta_data = await tool_get_eta(order_id, user_id, db)

    # Get rider name
    rider_name = "a rider"
    if order_data.get("rider_id"):
        rider = await db.execute(select(Rider).where(Rider.id == order_data["rider_id"]))
        r = rider.scalar_one_or_none()
        if r:
            user = await db.execute(select(User).where(User.id == r.user_id))
            u = user.scalar_one_or_none()
            if u:
                rider_name = u.full_name

    status = order_data["status"]
    eta_min = eta_data.get("eta_minutes")

    # Compute delay reason
    result = await db.execute(select(Order).where(Order.id == order_id))
    order = result.scalar_one_or_none()
    offer_timeouts = await _get_offer_timeout_count(order_id, db)
    delay = classify_delay(order, offer_timeouts, eta_min)
    delay_text = delay_reason_text(delay)

    if eta_min:
        eta_str = f"approximately {int(eta_min)} minutes"
    else:
        eta_str = "unknown"

    q_lower = question.lower()
    if "where" in q_lower or "track" in q_lower or "status" in q_lower:
        if status == "DELIVERED":
            return f"Your order #{order_id[:8]} has been delivered. 🎉"
        elif status == "CANCELLED":
            return f"Your order #{order_id[:8]} was cancelled."
        elif status == "PICKED_UP":
            return f"Your order #{order_id[:8]} is on the way with {rider_name} and will arrive in {eta_str}."
        elif status == "READY":
            return f"Your order #{order_id[:8]} is ready and waiting for rider pickup. ETA: {eta_str}."
        elif status == "ACCEPTED":
            return f"Your order #{order_id[:8]} is being prepared. ETA: {eta_str}."
        else:
            return f"Your order #{order_id[:8]} is {status}. ETA: {eta_str}."
    elif "late" in q_lower or "delay" in q_lower or "why" in q_lower:
        return f"Your order #{order_id[:8]} is currently {status}. {delay_text} ETA: {eta_str}."
    else:
        return f"Your order #{order_id[:8]} is currently {status}. ETA: {eta_str}. {delay_text}"


@router.post("/ask")
async def ask_support(
    body: SupportRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role != "customer":
        raise HTTPException(403, "Support is for customers only")

    order_id = body.order_id

    # If no order_id, try to find the most recent active order
    if not order_id:
        result = await db.execute(
            select(Order)
            .where(Order.customer_id == user.id, Order.status.notin_(["DELIVERED", "CANCELLED"]))
            .order_by(Order.placed_at.desc())
            .limit(1)
        )
        order = result.scalar_one_or_none()
        if order:
            order_id = order.id
        else:
            # Try last delivered
            result2 = await db.execute(
                select(Order)
                .where(Order.customer_id == user.id)
                .order_by(Order.placed_at.desc())
                .limit(1)
            )
            order2 = result2.scalar_one_or_none()
            if order2:
                order_id = order2.id

    if not order_id:
        return {"answer": "You don't have any orders yet. Place an order first!", "order_id": None}

    # Try LLM if configured
    if settings.OPENAI_API_KEY:
        try:
            answer = await _answer_with_llm(body.question, order_id, user.id, db)
            return {"answer": answer, "order_id": order_id}
        except Exception as e:
            logger.warning(f"LLM support failed, falling back to template: {e}")

    # Fallback: template answer
    answer = await _answer_from_data(body.question, order_id, user.id, db)
    return {"answer": answer, "order_id": order_id}


async def _answer_with_llm(question: str, order_id: str, user_id: str, db: AsyncSession) -> str:
    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

    tools = [
        {
            "type": "function",
            "function": {
                "name": "get_order",
                "description": "Get current order status and details",
                "parameters": {
                    "type": "object",
                    "properties": {"order_id": {"type": "string"}},
                    "required": ["order_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_order_timeline",
                "description": "Get the full timeline of events for an order",
                "parameters": {
                    "type": "object",
                    "properties": {"order_id": {"type": "string"}},
                    "required": ["order_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_rider_position",
                "description": "Get the current GPS position of the assigned rider",
                "parameters": {
                    "type": "object",
                    "properties": {"rider_id": {"type": "string"}},
                    "required": ["rider_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_eta",
                "description": "Get the estimated time of arrival for an order",
                "parameters": {
                    "type": "object",
                    "properties": {"order_id": {"type": "string"}},
                    "required": ["order_id"],
                },
            },
        },
    ]

    messages = [
        {
            "role": "system",
            "content": (
                "You are a helpful delivery support agent for Tomato Live. "
                "Answer questions about order status, location, and delays. "
                "ALWAYS use the provided tools to get real data. "
                "NEVER invent or guess order status, rider names, or ETAs. "
                "If a tool returns an error, say so honestly."
            ),
        },
        {"role": "user", "content": f"Order: {order_id}. Question: {question}"},
    ]

    # Tool call loop
    for _ in range(5):  # max 5 rounds
        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            tools=tools,
            tool_choice="auto",
        )
        msg = response.choices[0].message

        if not msg.tool_calls:
            # Final answer
            answer = msg.content or ""
            # Validate: answer must not be empty
            if not answer.strip():
                raise ValueError("Empty LLM response")
            return answer

        messages.append(msg)

        for tc in msg.tool_calls:
            fn_name = tc.function.name
            fn_args = json.loads(tc.function.arguments)

            if fn_name == "get_order":
                result = await tool_get_order(fn_args["order_id"], user_id, db)
            elif fn_name == "get_order_timeline":
                result = await tool_get_order_timeline(fn_args["order_id"], user_id, db)
            elif fn_name == "get_rider_position":
                result = await tool_get_rider_position(fn_args["rider_id"])
            elif fn_name == "get_eta":
                result = await tool_get_eta(fn_args["order_id"], user_id, db)
            else:
                result = {"error": "Unknown tool"}

            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps(result),
            })

    raise ValueError("LLM tool loop exceeded max rounds")
