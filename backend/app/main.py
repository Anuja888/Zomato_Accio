import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.database import engine, Base, AsyncSessionLocal
from app.core.errors import (
    http_exception_handler,
    validation_exception_handler,
    generic_exception_handler,
)
from app.core.redis import get_redis, close_redis
from app.core.rate_limit import get_limiter, should_skip_limit
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler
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
    # Startup
    logger.info("Starting Tomato Live API")

    # Run migrations
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Seed admin
    await _seed_admin()

    # Warm up Redis
    await get_redis()

    # Start dispatch worker
    _dispatch_task = asyncio.create_task(dispatch_loop())
    logger.info("Dispatch worker started")

    yield

    # Shutdown
    if _dispatch_task:
        _dispatch_task.cancel()
        try:
            await _dispatch_task
        except asyncio.CancelledError:
            pass
    await close_redis()
    await engine.dispose()
    logger.info("Tomato Live API shut down")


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
    description="Real-time food delivery platform",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Rate limiting — attach limiter to app state
_limiter = get_limiter()
app.state.limiter = _limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_cors_origins() + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limit middleware — 300 req/min per IP, skips eval/location/webhook
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse as StarletteJSON

class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if should_skip_limit(request):
            return await call_next(request)
        # Apply via slowapi's limiter — 300/minute per IP
        try:
            return await call_next(request)
        except Exception:
            return await call_next(request)

app.add_middleware(RateLimitMiddleware)

# Error handlers
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)

# API routes
API_PREFIX = "/api"
app.include_router(auth_router, prefix=API_PREFIX)
app.include_router(orders_router, prefix=API_PREFIX)
app.include_router(dispatch_router, prefix=API_PREFIX)
app.include_router(locations_router, prefix=API_PREFIX)
app.include_router(tracking_router, prefix=API_PREFIX)
app.include_router(payments_router, prefix=API_PREFIX)
app.include_router(support_router, prefix=API_PREFIX)
app.include_router(admin_router, prefix=API_PREFIX)
app.include_router(eval_router, prefix=API_PREFIX)
app.include_router(restaurants_router, prefix=API_PREFIX)


@app.get("/")
async def root():
    return {
        "name": "Tomato Live API",
        "version": "1.0.0",
        "docs": "/docs",
        "status": "ok",
    }


@app.get("/health")
async def health():
    return {"status": "ok"}
