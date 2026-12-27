from pydantic_settings import BaseSettings
from typing import List
import json


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/tomato_live"
    REDIS_URL: str = "redis://localhost:6379/0"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Render provides postgresql:// — convert to asyncpg driver
        if self.DATABASE_URL.startswith("postgresql://") and "+asyncpg" not in self.DATABASE_URL:
            object.__setattr__(self, 'DATABASE_URL', self.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1))
        elif self.DATABASE_URL.startswith("postgres://"):
            object.__setattr__(self, 'DATABASE_URL', self.DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1))

    JWT_SECRET: str = "tomato-live-dev-secret-change-in-prod"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    PAYMENT_WEBHOOK_SECRET: str = "whsec_aiopen_r2_test"

    OPENAI_API_KEY: str = ""

    ENABLE_EVAL_HOOKS: bool = False

    ADMIN_EMAIL: str = "admin@tomato.live"
    ADMIN_PASSWORD: str = "Admin@123"

    DISPATCH_RADIUS_KM: float = 5.0
    OFFER_TIMEOUT_SECONDS: int = 30
    RIDER_OFFLINE_TIMEOUT_SECONDS: int = 60

    APP_ENV: str = "development"
    CORS_ORIGINS: str = '["http://localhost:5173","http://localhost:3000"]'

    def get_cors_origins(self) -> List[str]:
        try:
            return json.loads(self.CORS_ORIGINS)
        except Exception:
            return [self.CORS_ORIGINS]

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
