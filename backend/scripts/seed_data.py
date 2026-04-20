"""
Bootstrap the database with the minimum required data for a fresh install.
Creates the super_admin account only — all other data is entered via the platform.
Idempotent: skips if admin already exists.
"""
import asyncio
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from sqlalchemy import select
from app.database import AsyncSessionLocal
from app.models.user import User, UserRole
from app.core.security import hash_password


async def seed():
    async with AsyncSessionLocal() as db:
        existing = await db.scalar(select(User).where(User.email == "admin@fraudsense.zm"))
        if existing:
            print("==> Database already bootstrapped. Skipping.")
            return

        print("==> Creating super admin account...")
        admin = User(
            id=str(uuid.uuid4()),
            email="admin@fraudsense.zm",
            hashed_password=hash_password("Admin@1234"),
            full_name="System Administrator",
            role=UserRole.SUPER_ADMIN,
        )
        db.add(admin)
        await db.commit()

        print("==> Bootstrap complete.")
        print("    Login: admin@fraudsense.zm / Admin@1234")
        print("    Change this password immediately after first login.")


if __name__ == "__main__":
    asyncio.run(seed())
