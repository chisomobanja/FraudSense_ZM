"""
Smoke-test authenticated FraudSense app API surfaces.

Usage:
    BASE_URL=https://fraudsenselabs.com \
    ADMIN_EMAIL=admin@example.com \
    ADMIN_PASSWORD='...' \
    python backend/scripts/smoke_authenticated_routes.py
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request


BASE_URL = os.getenv("BASE_URL", "http://localhost").rstrip("/")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@fraudsense.com")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")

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


def request(path: str, *, method: str = "GET", token: str | None = None, body: dict | None = None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(BASE_URL + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json, text/plain, */*")
    req.add_header("User-Agent", "FraudSense-SmokeTest/1.0")
    if token:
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


def main() -> int:
    status, login = request(
        "/api/v1/auth/login",
        method="POST",
        body={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
    )
    user_email = login.get("user", {}).get("email", "?") if isinstance(login, dict) else str(login)[:80]
    print(f"login {status} user={user_email}")
    if status != 200 or not isinstance(login, dict) or not login.get("access_token"):
        return 1

    token = login["access_token"]
    failed = False
    for label, path in ROUTES:
        route_status, payload = request(path, token=token)
        failed = failed or route_status != 200
        suffix = "" if route_status == 200 else f" {str(payload)[:120]}"
        print(f"{label:28} {route_status} size={size_of(payload)}{suffix}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
