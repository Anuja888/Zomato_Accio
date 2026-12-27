from pydantic_settings import BaseSettings
from typing import List
import json
import os


class Settings(BaseSettings):
    # Railway injects DATABASE_URL as postgresql:// or DATABASE_URL directly
    # Also check RAILWAY_ prefixed vars
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/tomato_live"
    REDIS_URL: str = "redis://localhost:6379/0"

    JWT_SECRET: str = "tomato-live-dev-secret-change-in-prod"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    PAYMENT_WEBHOOK_SECRET: str = "whsec_aiopen_r2_test"
    OPENAI_API_KEY: str = ""
    ENABLE_EVAL_HOOKS: bool = True

    ADMIN_EMAIL: str = "admin@tomato.live"
    ADMIN_PASSWORD: str = "TomatoLive2024"

    DISPATCH_RADIUS_KM: float = 5.0
    OFFER_TIMEOUT_SECONDS: int = 30
    RIDER_OFFLINE_TIMEOUT_SECONDS: int = 60

    APP_ENV: str = "development"
    CORS_ORIGINS: str = '["*"]'

    def model_post_init(self, __context):
        # Railway provides DATABASE_URL as postgres:// or postgresql://
        # Also check RAILWAY_DATABASE_URL, DATABASE_PUBLIC_URL etc.
        db = (
            os.environ.get("DATABASE_URL") or
            os.environ.get("DATABASE_PRIVATE_URL") or
            os.environ.get("DATABASE_PUBLIC_URL") or
            os.environ.get("RAILWAY_DATABASE_URL") or
            self.DATABASE_URL
        )
        if db.startswith("postgres://"):
            db = db.replace("postgres://", "postgresql+asyncpg://", 1)
        elif db.startswith("postgresql://") and "+asyncpg" not in db:
            db = db.replace("postgresql://", "postgresql+asyncpg://", 1)
        object.__setattr__(self, "DATABASE_URL", db)

        # Railway Redis: check REDIS_URL or REDIS_PRIVATE_URL
        redis = (
            os.environ.get("REDIS_URL") or
            os.environ.get("REDIS_PRIVATE_URL") or
            os.environ.get("REDIS_PUBLIC_URL") or
            self.REDIS_URL
        )
        object.__setattr__(self, "REDIS_URL", redis)

    def get_cors_origins(self) -> List[str]:
        try:
            return json.loads(self.CORS_ORIGINS)
        except Exception:
            return ["*"]

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
