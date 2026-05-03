"""
Bootstrap the database with the minimum required data for a fresh install.
Creates the super_admin account only - all other data is entered via the platform.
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
from app.config import settings


async def seed():
    admin_email = os.getenv("ADMIN_EMAIL", "admin@fraudsense.zm")
    admin_password = os.getenv("ADMIN_PASSWORD", "Admin@1234")

    async with AsyncSessionLocal() as db:
        existing = await db.scalar(select(User).where(User.email == admin_email))
        if existing:
            print("==> Database already bootstrapped. Skipping.")
            return

        print(f"==> Creating super admin account ({admin_email})...")
        admin = User(
            id=str(uuid.uuid4()),
            email=admin_email,
            hashed_password=hash_password(admin_password),
            full_name="System Administrator",
            role=UserRole.SUPER_ADMIN,
        )
        db.add(admin)
        await db.commit()

        print("==> Bootstrap complete.")
        print(f"    Login: {admin_email} / [password from ADMIN_PASSWORD env var]")
        print("    Change this password immediately after first login.")


if __name__ == "__main__":
    asyncio.run(seed())
