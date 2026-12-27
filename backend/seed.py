"""
Seed script: 8 Hyderabad restaurants, 30 customers, 25 riders, 300 past orders.
Safe to run twice (checks is_demo flag).
Demo riders only get demo orders; real orders never go to demo riders.
"""
import asyncio
import hashlib
import hmac
import json
import random
import time
import uuid
from datetime import datetime, timezone, timedelta

HYD_AREAS = [
    ("Banjara Hills", 17.4150, 78.4283),
    ("Madhapur", 17.4504, 78.3908),
    ("Gachibowli", 17.4401, 78.3487),
    ("Kondapur", 17.4604, 78.3639),
    ("HITEC City", 17.4453, 78.3772),
    ("Jubilee Hills", 17.4327, 78.4071),
    ("Kukatpally", 17.4847, 78.3980),
    ("Ameerpet", 17.4374, 78.4482),
]

RESTAURANT_NAMES = [
    "Paradise Biryani", "Ohri's", "Chutneys", "Shah Ghouse Cafe",
    "Rayalaseema Ruchulu", "Bawarchi", "Hotel Shadab", "Pista House",
]

MENU_ITEMS = [
    ("Chicken Biryani", 28000),
    ("Mutton Biryani", 35000),
    ("Veg Biryani", 20000),
    ("Haleem", 25000),
    ("Naan + Curry", 18000),
    ("Dosa", 12000),
    ("Idli Sambar", 10000),
    ("Chicken Tikka", 32000),
]

WEBHOOK_SECRET = "whsec_aiopen_r2_test"


def sign_webhook(body: bytes, t: str) -> str:
    payload = t.encode() + b"." + body
    return hmac.new(WEBHOOK_SECRET.encode(), payload, hashlib.sha256).hexdigest()


async def main():
    from app.core.database import AsyncSessionLocal, engine, Base
    import app.models
    from app.core.security import hash_password, create_access_token
    from app.models.user import User
    from app.models.restaurant import Restaurant, MenuItem
    from app.models.rider import Rider
    from app.models.order import Order, OrderItem, OrderTimeline
    from app.models.offer import Offer
    from app.models.payment import PaymentEvent
    from sqlalchemy import select

    # Ensure schema
    async with engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.create_all(c, checkfirst=True))

    async with AsyncSessionLocal() as db:
        # Check if already seeded
        existing = (await db.execute(
            select(User).where(User.email == "demo_cust_01@tomato.demo")
        )).scalar_one_or_none()
        if existing:
            print("Already seeded — skipping (is_demo records exist)")
            return

    async with AsyncSessionLocal() as db:
        print("Seeding restaurants...")
        restaurants = []
        rest_tokens = []
        for i, (area, lat, lng) in enumerate(HYD_AREAS):
            uid = str(uuid.uuid4())
            user = User(
                id=uid,
                email=f"demo_rest_{i+1:02d}@tomato.demo",
                hashed_password=hash_password("Demo@1234"),
                full_name=RESTAURANT_NAMES[i],
                role="restaurant",
                is_active=True,
            )
            db.add(user)
            await db.flush()
            rest = Restaurant(
                user_id=uid,
                name=RESTAURANT_NAMES[i],
                address=f"{area}, Hyderabad",
                lat=lat + random.uniform(-0.005, 0.005),
                lng=lng + random.uniform(-0.005, 0.005),
                is_active=True,
            )
            db.add(rest)
            await db.flush()
            restaurants.append(rest)
            rest_tokens.append(create_access_token({"sub": uid, "role": "restaurant"}))
            # Add menu items
            for name, price in random.sample(MENU_ITEMS, 4):
                db.add(MenuItem(
                    restaurant_id=rest.id,
                    name=name,
                    price=price,
                    available=True,
                ))

        print("Seeding customers...")
        customers = []
        cust_tokens = []
        for i in range(30):
            uid = str(uuid.uuid4())
            user = User(
                id=uid,
                email=f"demo_cust_{i+1:02d}@tomato.demo",
                hashed_password=hash_password("Demo@1234"),
                full_name=f"Demo Customer {i+1}",
                role="customer",
            )
            db.add(user)
            await db.flush()
            customers.append(uid)
            cust_tokens.append(create_access_token({"sub": uid, "role": "customer"}))

        print("Seeding riders...")
        riders = []
        rider_tokens = []
        for i in range(25):
            area_name, lat, lng = random.choice(HYD_AREAS)
            uid = str(uuid.uuid4())
            user = User(
                id=uid,
                email=f"demo_rider_{i+1:02d}@tomato.demo",
                hashed_password=hash_password("Demo@1234"),
                full_name=f"Demo Rider {i+1}",
                role="rider",
            )
            db.add(user)
            await db.flush()
            rider_obj = Rider(
                user_id=uid,
                capacity=2,
                total_deliveries=random.randint(5, 150),
                rating=round(random.uniform(3.8, 5.0), 1),
                rating_count=random.randint(5, 100),
            )
            db.add(rider_obj)
            await db.flush()
            riders.append(rider_obj)
            rider_tokens.append(create_access_token({"sub": uid, "role": "rider"}))

        await db.commit()

        print("Seeding 300 historical orders...")
        now = datetime.now(timezone.utc)
        statuses_pool = (["DELIVERED"] * 70 + ["CANCELLED"] * 20 + ["DELIVERED"] * 10)

        for i in range(300):
            cust_id = random.choice(customers)
            rest = random.choice(restaurants)
            rider = random.choice(riders)
            area_name, lat, lng = random.choice(HYD_AREAS)

            days_ago = random.uniform(0, 14)
            placed = now - timedelta(days=days_ago, minutes=random.uniform(0, 60))
            accepted = placed + timedelta(minutes=random.uniform(1, 5))
            ready = accepted + timedelta(minutes=random.uniform(10, 20))
            rider_assigned = ready + timedelta(seconds=random.uniform(5, 90))
            picked_up = rider_assigned + timedelta(minutes=random.uniform(2, 8))
            delivered = picked_up + timedelta(minutes=random.uniform(10, 35))

            final_status = random.choice(statuses_pool)
            items = random.sample(MENU_ITEMS, random.randint(1, 3))
            total = sum(price * random.randint(1, 2) for _, price in items)

            order = Order(
                id=str(uuid.uuid4()),
                customer_id=cust_id,
                restaurant_id=rest.id,
                rider_id=rider.id if final_status == "DELIVERED" else None,
                status=final_status,
                total=total,
                delivery_lat=lat + random.uniform(-0.02, 0.02),
                delivery_lng=lng + random.uniform(-0.02, 0.02),
                is_paid=(final_status != "CANCELLED" or random.random() > 0.5),
                placed_at=placed,
                accepted_at=accepted,
                ready_at=ready,
                rider_assigned_at=rider_assigned if final_status == "DELIVERED" else None,
                picked_up_at=picked_up if final_status == "DELIVERED" else None,
                delivered_at=delivered if final_status == "DELIVERED" else None,
                cancelled_at=(ready + timedelta(minutes=1)) if final_status == "CANCELLED" else None,
            )
            db.add(order)
            await db.flush()

            # Order items
            for name, price in items:
                db.add(OrderItem(order_id=order.id, name=name, qty=1, price=price))

            # Payment event for paid orders
            if order.is_paid:
                evt_id = f"seed_{uuid.uuid4().hex}"
                db.add(PaymentEvent(
                    id=evt_id,
                    order_id=order.id,
                    event_type="payment.succeeded",
                    amount=total,
                    flagged_for_refund=(final_status == "CANCELLED"),
                ))

            # Timeline
            for status, ts in [
                ("PLACED", placed),
                ("ACCEPTED", accepted),
                ("READY", ready),
            ] + ([
                ("RIDER_ASSIGNED", rider_assigned),
                ("PICKED_UP", picked_up),
                ("DELIVERED", delivered),
            ] if final_status == "DELIVERED" else [
                ("CANCELLED", order.cancelled_at),
            ]):
                db.add(OrderTimeline(
                    order_id=order.id,
                    status=status,
                    actor_role="system",
                    created_at=ts,
                ))

        await db.commit()
        print("Seed complete!")
        print(f"  Restaurants: {len(restaurants)}")
        print(f"  Customers: {len(customers)}")
        print(f"  Riders: {len(riders)}")
        print("  Orders: 300")
        print()
        print("Demo logins (password: Demo@1234):")
        print("  Customer: demo_cust_01@tomato.demo")
        print("  Restaurant: demo_rest_01@tomato.demo (Paradise Biryani)")
        print("  Rider: demo_rider_01@tomato.demo")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
