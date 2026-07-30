import redis.asyncio as aioredis
from typing import Tuple, List
from app.config import settings
import structlog

logger = structlog.get_logger()

_redis_client = None


async def get_redis():
    global _redis_client
    if _redis_client is None:
        if not settings.REDIS_URL and settings.is_strict_fraud_scoring:
            raise RuntimeError("redis_not_configured")
        _redis_client = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
    return _redis_client


class VelocityEngine:
    """Rule-based velocity checks using Redis sliding window counters."""

    def __init__(self):
        self.rules = settings.velocity_rules

    async def check(self, account: str, amount: float, timestamp: float) -> Tuple[float, List[str]]:
        try:
            r = await get_redis()
        except Exception as exc:
            if settings.is_strict_fraud_scoring:
                raise RuntimeError(f"velocity_engine_unavailable: {exc}") from exc
            return settings.VELOCITY_ENGINE_FAIL_SCORE, []

        max_score = 0.0
        reasons = []

        for rule in self.rules:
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
