"""
Impossible Travel Detection (FZ-T024).

Compares geo-coordinates and timestamps between successive transactions
for the same sender account. If the distance/time ratio exceeds realistic
travel speed, flags as impossible travel.

Reference: Zambia domestic travel — Lusaka to Copperbelt is ~4+ hours by road.
"""
import math
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Tuple
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.timeutil import naive_utc
from app.models.transaction import Transaction
import structlog

logger = structlog.get_logger()

MAX_TRAVEL_SPEED_KMH = 1000.0
LOOKBACK_HOURS = 24


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2))
         * math.sin(dlon / 2) ** 2)
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


async def detect_impossible_travel(
    db: AsyncSession,
    sender_account: str,
    current_lat: float | None,
    current_lng: float | None,
    current_timestamp: datetime | None = None,
) -> Tuple[float, List[str]]:
    if not current_lat or not current_lng:
        return 0.0, []

    now = naive_utc(current_timestamp)

    lookback_start = now - timedelta(hours=LOOKBACK_HOURS)
    result = await db.execute(
        select(Transaction)
        .where(
            Transaction.sender_account == sender_account,
            Transaction.latitude.isnot(None),
            Transaction.longitude.isnot(None),
            Transaction.created_at >= lookback_start,
            Transaction.created_at < now,
        )
        .order_by(desc(Transaction.created_at))
        .limit(5)
    )
    prev_tx = result.scalars().first()

    if not prev_tx:
        return 0.0, []

    distance = haversine_km(
        prev_tx.latitude, prev_tx.longitude, current_lat, current_lng
    )

    if distance < 5.0:
        return 0.0, []

    # Two far-apart transactions seconds apart are the strongest signal of a
    # cloned session, so floor the interval instead of skipping the check.
    time_delta_hours = max(abs((now - prev_tx.created_at).total_seconds()) / 3600.0, 0.01)

    speed = distance / time_delta_hours
    if speed <= MAX_TRAVEL_SPEED_KMH:
        return 0.0, []

    score = min(speed / (MAX_TRAVEL_SPEED_KMH * 3), 1.0)
    reasons = [
        f"Impossible travel: {distance:.0f}km in {time_delta_hours:.1f}h "
        f"({speed:.0f} km/h) from previous tx at ({prev_tx.latitude:.4f}, {prev_tx.longitude:.4f})"
    ]

    logger.info(
        "impossible_travel_detected",
        sender=sender_account,
        distance_km=round(distance),
        time_hours=round(time_delta_hours, 2),
        speed_kmh=round(speed),
        score=round(score, 4),
    )

    return score, reasons
