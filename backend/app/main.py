import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.database import engine, Base, AsyncSessionLocal
from app.core.errors import (
    http_exception_handler,
    validation_exception_handler,
    generic_exception_handler,
)
from app.core.redis import get_redis, close_redis
from app.workers.dispatch_worker import dispatch_loop

# Routers
from app.modules.auth.router import router as auth_router
from app.modules.orders.router import router as orders_router
from app.modules.dispatch.router import router as dispatch_router
from app.modules.locations.router import router as locations_router
from app.modules.tracking.router import router as tracking_router
from app.modules.payments.router import router as payments_router
from app.modules.support.router import router as support_router
from app.modules.admin.router import router as admin_router
from app.modules.eval.router import router as eval_router
from app.modules.restaurants.router import router as restaurants_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

_dispatch_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _dispatch_task
    logger.info("Starting Tomato Live API")

    if not settings.DATABASE_URL:
        logger.error("DATABASE_URL is empty — check Railway variables. /health will respond but all DB endpoints will fail.")
        yield
        return

    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.create_all(c, checkfirst=True))

    # Ensure rider_assigned_at column exists
    from sqlalchemy import text
    async with engine.begin() as conn:
        try:
            await conn.execute(text(
                "ALTER TABLE orders ADD COLUMN IF NOT EXISTS rider_assigned_at TIMESTAMPTZ"
            ))
        except Exception:
            pass

    await _seed_admin()
    await get_redis()
    _dispatch_task = asyncio.create_task(dispatch_loop())
    logger.info("Dispatch worker started")

    yield

    if _dispatch_task:
        _dispatch_task.cancel()
        try:
            await _dispatch_task
        except asyncio.CancelledError:
            pass
    await close_redis()
    await engine.dispose()
    logger.info("Tomato Live shut down")


async def _seed_admin():
    from sqlalchemy import select
    from app.models.user import User
    from app.core.security import hash_password

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(User).where(User.email == settings.ADMIN_EMAIL)
        )
        if not result.scalar_one_or_none():
            admin = User(
                email=settings.ADMIN_EMAIL,
                hashed_password=hash_password(settings.ADMIN_PASSWORD),
                full_name="Admin",
                role="admin",
            )
            db.add(admin)
            await db.commit()
            logger.info(f"Admin seeded: {settings.ADMIN_EMAIL}")


app = FastAPI(
    title="Tomato Live API",
    description="Real-time food delivery platform — 50k orders/day, smart dispatch",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS — allow all origins (tighten per env if needed)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Error handlers
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)

# API routes
API = "/api"
app.include_router(auth_router,        prefix=API)
app.include_router(orders_router,      prefix=API)
app.include_router(dispatch_router,    prefix=API)
app.include_router(locations_router,   prefix=API)
app.include_router(tracking_router,    prefix=API)
app.include_router(payments_router,    prefix=API)
app.include_router(support_router,     prefix=API)
app.include_router(admin_router,       prefix=API)
app.include_router(eval_router,        prefix=API)
app.include_router(restaurants_router, prefix=API)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/")
async def root():
    return {"name": "Tomato Live API", "version": "1.0.0", "docs": "/docs", "status": "ok"}
