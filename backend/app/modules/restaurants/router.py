from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, field_validator
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from datetime import datetime, timezone

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.restaurant import Restaurant, MenuItem
from app.models.order import Order
from app.models.user import User

router = APIRouter(prefix="/restaurants", tags=["restaurants"])


@router.get("")
async def list_restaurants(
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    query = select(Restaurant).where(Restaurant.is_active == True)
    if search:
        query = query.where(Restaurant.name.ilike(f"%{search}%"))
    query = query.offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(query)
    restaurants = result.scalars().all()

    return {
        "restaurants": [
            {
                "id": r.id,
                "name": r.name,
                "address": r.address,
                "lat": r.lat,
                "lng": r.lng,
            }
            for r in restaurants
        ]
    }


@router.get("/{restaurant_id}")
async def get_restaurant(restaurant_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Restaurant).where(Restaurant.id == restaurant_id))
    r = result.scalar_one_or_none()
    if not r:
        raise HTTPException(404, "Restaurant not found")
    return {"id": r.id, "name": r.name, "address": r.address, "lat": r.lat, "lng": r.lng}


@router.get("/{restaurant_id}/menu")
async def get_menu(restaurant_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(MenuItem).where(MenuItem.restaurant_id == restaurant_id, MenuItem.available == True)
    )
    items = result.scalars().all()
    return {
        "items": [
            {"id": i.id, "name": i.name, "description": i.description, "price": i.price, "available": i.available}
            for i in items
        ]
    }


class MenuItemCreate(BaseModel):
    name: str
    description: Optional[str] = None
    price: int

    @field_validator("price")
    @classmethod
    def price_positive(cls, v):
        if v <= 0:
            raise ValueError("price must be positive")
        return v


@router.post("/{restaurant_id}/menu", status_code=201)
async def add_menu_item(
    restaurant_id: str,
    body: MenuItemCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rest = await _get_my_restaurant(restaurant_id, user, db)
    item = MenuItem(
        restaurant_id=restaurant_id,
        name=body.name,
        description=body.description,
        price=body.price,
    )
    db.add(item)
    await db.commit()
    return {"id": item.id, "name": item.name, "price": item.price}


@router.patch("/{restaurant_id}/menu/{item_id}")
async def update_menu_item(
    restaurant_id: str,
    item_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await _get_my_restaurant(restaurant_id, user, db)
    result = await db.execute(
        select(MenuItem).where(MenuItem.id == item_id, MenuItem.restaurant_id == restaurant_id)
    )
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(404, "Menu item not found")

    if "name" in body:
        item.name = body["name"]
    if "price" in body:
        item.price = int(body["price"])
    if "available" in body:
        item.available = bool(body["available"])
    if "description" in body:
        item.description = body["description"]
    item.updated_at = datetime.now(timezone.utc)
    await db.commit()
    return {"id": item.id, "name": item.name, "price": item.price, "available": item.available}


@router.get("/{restaurant_id}/orders")
async def get_restaurant_orders(
    restaurant_id: str,
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await _get_my_restaurant(restaurant_id, user, db)
    query = select(Order).where(Order.restaurant_id == restaurant_id)
    if status:
        query = query.where(Order.status == status.upper())
    query = query.order_by(Order.placed_at.desc()).limit(100)
    result = await db.execute(query)
    orders = result.scalars().all()
    return {
        "orders": [
            {"id": o.id, "status": o.status, "total": o.total, "is_paid": o.is_paid, "placed_at": o.placed_at.isoformat()}
            for o in orders
        ]
    }


async def _get_my_restaurant(restaurant_id: str, user: User, db: AsyncSession) -> Restaurant:
    if user.role == "admin":
        result = await db.execute(select(Restaurant).where(Restaurant.id == restaurant_id))
    else:
        if user.role != "restaurant":
            raise HTTPException(403, "Only restaurants can manage menus")
        result = await db.execute(
            select(Restaurant).where(Restaurant.user_id == user.id, Restaurant.id == restaurant_id)
        )
    r = result.scalar_one_or_none()
    if not r:
        raise HTTPException(404, "Restaurant not found or not yours")
    return r
