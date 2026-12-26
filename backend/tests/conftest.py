"""Test configuration and fixtures."""
import asyncio
import hashlib
import hmac
import json
import time
import uuid
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.core.database import Base, get_db
from app.core.config import settings
from app.main import app

# Use in-memory SQLite for tests or a test PostgreSQL DB
TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/tomato_test"

test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


async def override_get_db():
    async with TestSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


@pytest_asyncio.fixture(scope="session")
async def setup_db():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client(setup_db) -> AsyncGenerator[AsyncClient, None]:
    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


def make_webhook_payload(order_id: str, amount: int, event_id: str = None) -> tuple[bytes, str]:
    """Create a signed webhook payload."""
    if not event_id:
        event_id = f"evt_{uuid.uuid4().hex}"
    body = json.dumps({
        "id": event_id,
        "type": "payment.succeeded",
        "data": {"order_id": order_id, "amount": amount},
    }).encode()
    t = str(int(time.time()))
    payload = f"{t}.".encode() + body
    sig = hmac.new(settings.PAYMENT_WEBHOOK_SECRET.encode(), payload, hashlib.sha256).hexdigest()
    return body, f"t={t},v1={sig}"


async def register_user(client: AsyncClient, role: str, email: str = None, password: str = "Test@123") -> dict:
    email = email or f"{role}_{uuid.uuid4().hex[:8]}@test.com"
    resp = await client.post("/api/auth/register", json={
        "email": email,
        "password": password,
        "full_name": f"Test {role.capitalize()}",
        "role": role,
    })
    assert resp.status_code == 201, resp.text
    return resp.json()


async def create_order(client: AsyncClient, customer_token: str, restaurant_id: str, idem_key: str = None) -> dict:
    headers = {"Authorization": f"Bearer {customer_token}"}
    if idem_key:
        headers["Idempotency-Key"] = idem_key
    resp = await client.post("/api/orders", headers=headers, json={
        "restaurant_id": restaurant_id,
        "items": [{"name": "Burger", "qty": 1, "price": 25000}],  # ₹250 in paise
        "delivery": {"lat": 12.9716, "lng": 77.5946},
    })
    return resp
