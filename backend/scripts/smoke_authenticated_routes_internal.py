"""
Internal authenticated smoke test for VPS/container use.

This does not need an admin password. It must be run in a trusted backend
environment where the app can read the database and SECRET_KEY.

Usage:
    docker compose -f docker-compose.prod.yml exec backend \
      python /app/scripts/smoke_authenticated_routes_internal.py

Optional:
    BASE_URL=http://localhost:8000 SMOKE_USER_EMAIL=admin@example.com python ...
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.core.security import create_access_token
from app.database import AsyncSessionLocal
from app.models.user import User, UserRole


BASE_URL = os.getenv("BASE_URL", "http://localhost:8000").rstrip("/")
SMOKE_USER_EMAIL = os.getenv("SMOKE_USER_EMAIL")

ROUTES = [
    ("/app", "/api/v1/dashboard/overview"),
    ("/app/transactions", "/api/v1/transactions?limit=5"),
    ("/app/alerts", "/api/v1/alerts?limit=5"),
    ("/app/cases", "/api/v1/cases?limit=5"),
    ("/app/entities", "/api/v1/entities?limit=5"),
    ("/app/screenshots", "/api/v1/screenshots/stats"),
    ("/app/screenshots pending", "/api/v1/screenshots/pending?limit=5"),
    ("/app/training", "/api/v1/training/overview"),
    ("/app/models", "/api/v1/models/performance"),
    ("/app/users", "/api/v1/users"),
    ("/app/intelligence", "/api/v1/intelligence/knowledge-graph/stats"),
    ("/app/leads", "/api/v1/leads/investigations?limit=5"),
    ("/app/flora", "/api/v1/flora/status"),
    ("/app/research", "/api/v1/research/matrix"),
]


async def get_smoke_user() -> User | None:
    async with AsyncSessionLocal() as db:
        if SMOKE_USER_EMAIL:
            result = await db.execute(
                select(User).where(User.email == SMOKE_USER_EMAIL, User.is_active == True)
            )
            return result.scalar_one_or_none()

        result = await db.execute(
            select(User)
            .where(
                User.is_active == True,
                User.role.in_([UserRole.SUPER_ADMIN, UserRole.ADMIN]),
            )
            .order_by(User.created_at.asc())
        )
        return result.scalars().first()


def request(path: str, *, token: str):
    req = urllib.request.Request(BASE_URL + path, method="GET")
    req.add_header("Accept", "application/json, text/plain, */*")
    req.add_header("User-Agent", "FraudSense-InternalSmokeTest/1.0")
    req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read(65536)
            parsed = json.loads(raw.decode("utf-8") or "null") if raw else None
            return resp.status, parsed
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(300).decode("utf-8", errors="replace")
    except Exception as exc:  # pragma: no cover - diagnostic script
        return "ERR", str(exc)


def size_of(payload) -> int | str:
    if isinstance(payload, list):
        return len(payload)
    if isinstance(payload, dict):
        return len(payload.keys())
    return "-"


async def main() -> int:
    user = await get_smoke_user()
    if not user:
        print("No active admin/super-admin user found. Set SMOKE_USER_EMAIL to an active admin email.")
        return 1

    token = create_access_token({"sub": user.id}, expires_delta=timedelta(minutes=15))
    print(f"internal_auth 200 user={user.email} role={user.role.value if hasattr(user.role, 'value') else user.role}")

    failed = False
    for label, path in ROUTES:
        route_status, payload = request(path, token=token)
        failed = failed or route_status != 200
        suffix = "" if route_status == 200 else f" {str(payload)[:120]}"
        print(f"{label:28} {route_status} size={size_of(payload)}{suffix}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
