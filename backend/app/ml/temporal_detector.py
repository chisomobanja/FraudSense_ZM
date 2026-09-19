"""
Temporal Pattern Matching Detection (FZ-T053).

Detects scripted/automated fraudulent transactions by analyzing:
1. Same amount at same time-of-day from same sender (daily pattern)
2. Regular interval transactions (hourly, daily cadence)
3. Automated burst patterns (micro-tx at exact intervals)

Uses DB to query recent transaction history for the sender account.
"""
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Tuple
from collections import Counter
from sqlalchemy import select, func, extract
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.timeutil import naive_utc
from app.models.transaction import Transaction
import structlog

logger = structlog.get_logger()

LOOKBACK_DAYS = 7
REGULAR_INTERVAL_THRESHOLD_SEC = 30
MIN_PATTERN_COUNT = 3
SAME_HOUR_TOLERANCE = 1


async def detect_temporal_pattern(
    db: AsyncSession,
    sender_account: str,
    amount: float,
    current_timestamp: datetime | None = None,
) -> Tuple[float, List[str]]:
    reasons: List[str] = []
    score = 0.0

    now = naive_utc(current_timestamp)
    lookback = now - timedelta(days=LOOKBACK_DAYS)

    result = await db.execute(
        select(Transaction)
        .where(
            Transaction.sender_account == sender_account,
            Transaction.created_at >= lookback,
            Transaction.created_at < now,
        )
        .order_by(Transaction.created_at.desc())
        .limit(100)
    )
    recent_txs = result.scalars().all()

    if len(recent_txs) < MIN_PATTERN_COUNT:
        return 0.0, []

    current_hour = now.hour

    same_amount_same_hour = 0
    for tx in recent_txs:
        if abs(tx.amount - amount) < 0.01 and abs(tx.created_at.hour - current_hour) <= SAME_HOUR_TOLERANCE:
            same_amount_same_hour += 1

    if same_amount_same_hour >= MIN_PATTERN_COUNT:
        score = max(score, 0.75)
        reasons.append(
            f"K{amount:.0f} sent at ~{current_hour}:00 — same amount/hour appears "
            f"{same_amount_same_hour}x in recent history (scripted pattern)"
        )

    if len(recent_txs) >= 3:
        timestamps = sorted([tx.created_at for tx in recent_txs[:10]])
        intervals = [
            abs((timestamps[i] - timestamps[i + 1]).total_seconds())
            for i in range(len(timestamps) - 1)
        ]
        if intervals:
            avg_interval = sum(intervals) / len(intervals)
            if 30 <= avg_interval <= 3600:
                variance = sum((i - avg_interval) ** 2 for i in intervals) / len(intervals)
                if variance < REGULAR_INTERVAL_THRESHOLD_SEC ** 2 and len(intervals) >= MIN_PATTERN_COUNT - 1:
                    score = max(score, 0.8)
                    reasons.append(
                        f"Regular interval tx detected: ~{avg_interval:.0f}s between "
                        f"{len(intervals) + 1} transactions (automated script behavior)"
                    )

    hour_counts = Counter(tx.created_at.hour for tx in recent_txs)
    peak_hour, peak_count = hour_counts.most_common(1)[0]
    total_txs = len(recent_txs)
    if total_txs >= 5 and peak_count >= total_txs * 0.4 and peak_count >= MIN_PATTERN_COUNT:
        score = max(score, 0.65)
        reasons.append(
            f"{peak_count}/{total_txs} transactions cluster at {peak_hour}:00 — "
            f"temporal concentration pattern"
        )

    if score > 0:
        logger.info(
            "temporal_pattern_detected",
            sender=sender_account,
            score=round(score, 4),
            pattern_reasons=len(reasons),
        )

    return score, reasons
