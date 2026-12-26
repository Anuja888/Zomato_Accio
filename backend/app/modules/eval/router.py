"""
Eval hooks for automated testing.
Only active when ENABLE_EVAL_HOOKS=true.
POST /api/eval/actors - create test actors
"""
import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from app.core.database import get_db
from app.core.config import settings
from app.core.security import hash_password, create_access_token
from app.models.user import User
from app.models.restaurant import Restaurant
from app.models.rider import Rider

router = APIRouter(prefix="/eval", tags=["eval"])


class NearLocation(BaseModel):
    lat: float
    lng: float


class ActorsRequest(BaseModel):
    riders: int = 1
    restaurants: int = 1
    customers: int = 1
    near: NearLocation
    rider_capacity: int = 2


@router.post("/actors")
async def create_actors(
    body: ActorsRequest,
    db: AsyncSession = Depends(get_db),
):
    if not settings.ENABLE_EVAL_HOOKS:
        raise HTTPException(404, "Not found")

    riders = []
    restaurants = []
    customers = []

    # Create riders
    for i in range(body.riders):
        uid = str(uuid.uuid4())
        email = f"rider_{uid[:8]}@eval.test"
        user = User(
            id=uid,
            email=email,
            hashed_password=hash_password("eval_password"),
            full_name=f"Eval Rider {i+1}",
            role="rider",
        )
        db.add(user)
        await db.flush()

        rider = Rider(
            user_id=uid,
            capacity=body.rider_capacity,
        )
        db.add(rider)
        await db.flush()

        token = create_access_token({"sub": uid, "role": "rider"})
        riders.append({"id": rider.id, "user_id": uid, "token": token, "capacity": body.rider_capacity})

    # Create restaurants
    for i in range(body.restaurants):
        uid = str(uuid.uuid4())
        email = f"restaurant_{uid[:8]}@eval.test"
        user = User(
            id=uid,
            email=email,
            hashed_password=hash_password("eval_password"),
            full_name=f"Eval Restaurant {i+1}",
            role="restaurant",
        )
        db.add(user)
        await db.flush()

        restaurant = Restaurant(
            user_id=uid,
            name=f"Eval Restaurant {i+1}",
            lat=body.near.lat,
            lng=body.near.lng,
        )
        db.add(restaurant)
        await db.flush()

        token = create_access_token({"sub": uid, "role": "restaurant"})
        restaurants.append({"id": restaurant.id, "user_id": uid, "token": token})

    # Create customers
    for i in range(body.customers):
        uid = str(uuid.uuid4())
        email = f"customer_{uid[:8]}@eval.test"
        user = User(
            id=uid,
            email=email,
            hashed_password=hash_password("eval_password"),
            full_name=f"Eval Customer {i+1}",
            role="customer",
        )
        db.add(user)
        await db.flush()

        token = create_access_token({"sub": uid, "role": "customer"})
        customers.append({"id": uid, "token": token})

    await db.commit()

    return {
        "riders": riders,
        "restaurants": restaurants,
        "customers": customers,
    }
