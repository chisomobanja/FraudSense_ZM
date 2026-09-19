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

    async def check(
        self, account: str, amount: float, timestamp: float, record: bool = True
    ) -> Tuple[float, List[str]]:
        """Evaluate velocity rules for `account`.

        `record=True` registers this transaction in the sliding windows and must be
        done exactly once per real transaction (by the scoring engine). Anything that
        merely re-inspects an already-scored transaction (Flora watchers, replays)
        must pass `record=False`, otherwise each transaction is counted several times
        and ordinary customers trip the "5 in 2 minutes" block.
        """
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
                if record:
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

    async def check_transaction(self, transaction: dict, timestamp: float) -> Tuple[float, List[str]]:
        """Check sender velocity plus receiver fan-in and rapid cash-out patterns."""
        sender = str(transaction.get("sender_account", "") or "")
        receiver = str(transaction.get("receiver_account", "") or "")
        amount = float(transaction.get("amount", 0) or 0)
        category = str(transaction.get("merchant_category", "") or "")
        max_score, reasons = await self.check(sender, amount, timestamp)

        try:
            r = await get_redis()
            incoming_key = f"velocity:incoming:{receiver}"
            cutoff_2m = timestamp - 120
            await r.zremrangebyscore(incoming_key, "-inf", cutoff_2m)
            await r.zadd(incoming_key, {f"{sender}:{timestamp}:{amount}": timestamp})
            await r.expire(incoming_key, 3660)
            members = await r.zrangebyscore(incoming_key, cutoff_2m, "+inf")
            unique_senders = {member.split(":", 1)[0] for member in members}
            if len(members) >= 5 and len(unique_senders) >= 4:
                max_score = max(max_score, 0.85)
                reasons.append(
                    f"Rapid fan-in to receiver: {len(members)} transfers from "
                    f"{len(unique_senders)} senders in 2 minutes"
                )

            if category == "atm_withdrawal":
                sender_incoming_key = f"velocity:incoming:{sender}"
                recent_inbound = await r.zcount(sender_incoming_key, timestamp - 3600, "+inf")
                if recent_inbound >= 1:
                    max_score = max(max_score, 0.85)
                    reasons.append(
                        f"Rapid cash-out after {recent_inbound} inbound transfer(s) within 1 hour"
                    )
        except Exception as exc:
            if settings.is_strict_fraud_scoring:
                raise RuntimeError(f"velocity_context_unavailable: {exc}") from exc
            logger.warning("velocity_context_failed", error=str(exc))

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
