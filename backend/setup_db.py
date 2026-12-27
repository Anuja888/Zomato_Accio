"""
Run at startup to create/update schema.
Safe to run multiple times (create_all with checkfirst).
Also seeds the admin user.
"""
import asyncio
import os
import sys


async def main():
    from app.core.database import engine, Base
    import app.models  # noqa – registers all models

    async with engine.begin() as conn:
        # create_all with checkfirst=True: adds new tables/columns without dropping existing data
        await conn.run_sync(lambda c: Base.metadata.create_all(c, checkfirst=True))

    print("Schema OK")

    # Add rider_assigned_at column if missing (for existing deployments)
    from sqlalchemy import text
    async with engine.begin() as conn:
        try:
            await conn.execute(text(
                "ALTER TABLE orders ADD COLUMN IF NOT EXISTS rider_assigned_at TIMESTAMPTZ"
            ))
            print("rider_assigned_at column ensured")
        except Exception as e:
            print(f"Column check: {e}")

    # Seed admin
    from app.core.database import AsyncSessionLocal
    from sqlalchemy import select
    from app.models.user import User
    from app.core.security import hash_password
    from app.core.config import settings

    async with AsyncSessionLocal() as db:
        exists = (await db.execute(
            select(User).where(User.email == settings.ADMIN_EMAIL)
        )).scalar_one_or_none()
        if not exists:
            admin = User(
                email=settings.ADMIN_EMAIL,
                hashed_password=hash_password(settings.ADMIN_PASSWORD),
                full_name="Admin",
                role="admin",
            )
            db.add(admin)
            await db.commit()
            print(f"Admin seeded: {settings.ADMIN_EMAIL}")
        else:
            print(f"Admin exists: {settings.ADMIN_EMAIL}")

    await engine.dispose()
    print("Setup complete")


if __name__ == "__main__":
    asyncio.run(main())
