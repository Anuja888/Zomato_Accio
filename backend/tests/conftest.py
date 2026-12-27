"""
Test configuration.
Each test gets its own event loop (pytest-asyncio default).
Engine and sessionmaker are created per-test to avoid cross-loop connection issues.
"""
import hashlib
import hmac
import json
import time
import uuid
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5435/tomato_test"
TEST_REDIS_URL    = "redis://localhost:6380/1"


def _make_engine():
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
    engine = create_async_engine(
        TEST_DATABASE_URL, echo=False, pool_pre_ping=True,
        pool_size=5, max_overflow=10,
    )
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return engine, session_factory


# ── Schema — created once, reused across all tests ───────────────────────────

_schema_created = False


async def _ensure_schema():
    global _schema_created
    if _schema_created:
        return
    from app.core.database import Base
    import app.models  # noqa
    engine, _ = _make_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()
    _schema_created = True


# ── Per-test client fixture ───────────────────────────────────────────────────

@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    await _ensure_schema()

    from app.core.config import settings
    settings.DATABASE_URL   = TEST_DATABASE_URL
    settings.REDIS_URL      = TEST_REDIS_URL
    settings.ENABLE_EVAL_HOOKS = True

    from app.core.database import get_db
    from app.main import app

    # Fresh engine per test
    engine, session_factory = _make_engine()

    async def _override_get_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = _override_get_db

    # Reset the global Redis pool so each test gets a fresh connection on its loop
    import app.core.redis as _redis_mod
    _redis_mod._redis_pool = None

    # Flush Redis
    import redis.asyncio as aioredis
    r = aioredis.from_url(TEST_REDIS_URL, decode_responses=True)
    await r.flushdb()
    await r.aclose()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c

    app.dependency_overrides.clear()
    # Reset Redis pool so it's not reused by the next test's loop
    import app.core.redis as _redis_mod
    if _redis_mod._redis_pool:
        try:
            await _redis_mod._redis_pool.aclose()
        except Exception:
            pass
        _redis_mod._redis_pool = None
    await engine.dispose()


# Expose session_factory for tests that need direct DB access within the same test
@pytest_asyncio.fixture
async def db_session():
    await _ensure_schema()
    engine, session_factory = _make_engine()
    async with session_factory() as session:
        yield session
    await engine.dispose()


# ── Helpers ───────────────────────────────────────────────────────────────────

def make_webhook_payload(order_id: str, amount: int, event_id: str = None) -> tuple[bytes, str]:
    from app.core.config import settings
    if not event_id:
        event_id = f"evt_{uuid.uuid4().hex}"
    body = json.dumps({
        "id": event_id,
        "type": "payment.succeeded",
        "data": {"order_id": order_id, "amount": amount},
    }).encode()
    t = str(int(time.time()))
    payload = t.encode() + b"." + body
    sig = hmac.new(settings.PAYMENT_WEBHOOK_SECRET.encode(), payload, hashlib.sha256).hexdigest()
    return body, f"t={t},v1={sig}"


async def register_user(client: AsyncClient, role: str, email: str = None) -> dict:
    email = email or f"{role}_{uuid.uuid4().hex[:8]}@test.com"
    resp = await client.post("/api/auth/register", json={
        "email": email,
        "password": "Test@1234",
        "full_name": f"Test {role.capitalize()}",
        "role": role,
    })
    assert resp.status_code == 201, f"register failed ({role}): {resp.text}"
    return resp.json()


async def create_order_request(
    client: AsyncClient, token: str, restaurant_id: str, idem_key: str = None
):
    headers = {"Authorization": f"Bearer {token}"}
    if idem_key:
        headers["Idempotency-Key"] = idem_key
    return await client.post("/api/orders", headers=headers, json={
        "restaurant_id": restaurant_id,
        "items": [{"name": "Burger", "qty": 1, "price": 25000}],
        "delivery": {"lat": 12.9716, "lng": 77.5946},
    })


async def get_restaurant_id(client: AsyncClient, restaurant_token: str) -> str:
    me = await client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {restaurant_token}"},
    )
    user_id = me.json()["id"]

    engine, session_factory = _make_engine()
    try:
        from sqlalchemy import select
        from app.models.restaurant import Restaurant
        async with session_factory() as db:
            result = await db.execute(select(Restaurant).where(Restaurant.user_id == user_id))
            rest = result.scalar_one_or_none()
            if rest:
                if rest.lat is None:
                    rest.lat = 12.9716
                    rest.lng = 77.5946
                    await db.commit()
                return rest.id
    finally:
        await engine.dispose()
    raise RuntimeError(f"Restaurant row not found for user {user_id}")
