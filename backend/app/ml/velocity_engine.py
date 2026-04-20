import redis.asyncio as aioredis
from typing import Tuple, List
from app.config import settings
import structlog

logger = structlog.get_logger()

_redis_client = None


async def get_redis():
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
    return _redis_client


class VelocityEngine:
    """Rule-based velocity checks using Redis sliding window counters."""

    RULES = [
        {"name": "5_in_2min", "max_count": 5, "window_sec": 120, "score": 0.9, "reason": "5+ transactions in 2 minutes"},
        {"name": "10_in_10min", "max_count": 10, "window_sec": 600, "score": 0.7, "reason": "10+ transactions in 10 minutes"},
        {"name": "3_large_in_1hr", "max_count": 3, "window_sec": 3600, "score": 0.8, "reason": "3+ large transactions in 1 hour", "amount_threshold": 5000},
        {"name": "20_in_1hr", "max_count": 20, "window_sec": 3600, "score": 0.6, "reason": "20+ transactions in 1 hour"},
        {"name": "50_in_24hr", "max_count": 50, "window_sec": 86400, "score": 0.5, "reason": "50+ transactions in 24 hours"},
    ]

    async def check(self, account: str, amount: float, timestamp: float) -> Tuple[float, List[str]]:
        try:
            r = await get_redis()
        except Exception:
            return 0.0, []

        max_score = 0.0
        reasons = []

        for rule in self.RULES:
            key = f"velocity:{account}:{rule['name']}"
            window = rule["window_sec"]
            cutoff = timestamp - window

            if rule.get("amount_threshold") and amount < rule["amount_threshold"]:
                continue

            try:
                await r.zremrangebyscore(key, "-inf", cutoff)
                await r.zadd(key, {f"{timestamp}:{amount}": timestamp})
                await r.expire(key, window + 60)

                count = await r.zcard(key)
                if count >= rule["max_count"]:
                    if rule["score"] > max_score:
                        max_score = rule["score"]
                    reasons.append(f"{rule['reason']} (count: {count})")
            except Exception as e:
                logger.warning("velocity_rule_failed", rule=rule["name"], error=str(e))

        return max_score, reasons

    async def get_transaction_count(self, account: str, window_sec: int = 3600) -> int:
        try:
            r = await get_redis()
            import time
            key = f"velocity:{account}:20_in_1hr"
            cutoff = time.time() - window_sec
            await r.zremrangebyscore(key, "-inf", cutoff)
            return await r.zcard(key)
        except Exception:
            return 0


velocity_engine = VelocityEngine()
