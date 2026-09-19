"""
Cross-Border Mobile Money Abuse Detection (FZ-T057).

Synthetic proxy detector that infers cross-border risk from account country
codes, non-Zambian geo signals, border-corridor cities, and corridor changes
across recent transaction history.
"""
from datetime import datetime, timezone, timedelta
from typing import List, Tuple

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.timeutil import naive_utc
from app.models.transaction import Transaction
import structlog

logger = structlog.get_logger()

LOOKBACK_DAYS = 14
BORDER_CORRIDOR_CITIES = {
    "chirundu", "livingstone", "kazungula", "nakonde", "chipata",
    "solwezi", "kasumbalesa", "ndola", "kitwe", "mongu",
}
NON_ZM_PREFIXES = ("243", "263", "265", "255", "244", "267", "264")


def _normalize(value: str | None) -> str:
    return (value or "").strip().lower()


def _digits(value: str | None) -> str:
    return "".join(ch for ch in (value or "") if ch.isdigit())


def _is_foreign_msisdn(account: str | None) -> bool:
    digits = _digits(account)
    if not digits:
        return False
    if digits.startswith("260"):
        return False
    return digits.startswith(NON_ZM_PREFIXES)


async def detect_cross_border_abuse(
    db: AsyncSession,
    sender_account: str,
    receiver_account: str,
    amount: float,
    currency: str | None,
    location_country: str | None,
    location_city: str | None,
    current_timestamp: datetime | None = None,
) -> Tuple[float, List[str]]:
    now = naive_utc(current_timestamp)
    country = _normalize(location_country)
    city = _normalize(location_city)
    reasons: List[str] = []
    score = 0.0

    if country and country not in {"zm", "zambia"}:
        score += 0.3
        reasons.append(f"Cross-border proxy: transaction geolocated to {location_country}")

    if city in BORDER_CORRIDOR_CITIES:
        score += 0.15
        reasons.append(f"Cross-border proxy: activity originates from border corridor city {location_city}")

    if _is_foreign_msisdn(sender_account) or _is_foreign_msisdn(receiver_account):
        score += 0.25
        reasons.append("Cross-border proxy: sender or receiver account uses a non-Zambian country code")

    if currency and _normalize(currency) != "zmw":
        score += 0.15
        reasons.append(f"Cross-border proxy: transaction currency {currency} differs from default domestic ZMW")

    lookback = now - timedelta(days=LOOKBACK_DAYS)
    result = await db.execute(
        select(Transaction)
        .where(
            Transaction.sender_account == sender_account,
            Transaction.created_at >= lookback,
            Transaction.created_at < now,
        )
        .order_by(desc(Transaction.created_at))
        .limit(20)
    )
    txs = result.scalars().all()
    prior_countries = {_normalize(tx.location_country) for tx in txs if _normalize(tx.location_country)}
    if country and prior_countries and country not in prior_countries:
        score += 0.15
        reasons.append(
            f"Cross-border proxy: account shifted from {sorted(prior_countries)} to {country} within {LOOKBACK_DAYS}d"
        )

    if amount >= 5000 and (country not in {"", "zm", "zambia"} or _is_foreign_msisdn(receiver_account)):
        score += 0.1
        reasons.append(f"Cross-border proxy: high-value K{amount:,.0f} transfer on a cross-border corridor")

    score = min(score, 0.85)
    if score < 0.4 or not reasons:
        return 0.0, []

    logger.info(
        "cross_border_abuse_detected",
        sender=sender_account,
        receiver=receiver_account,
        score=round(score, 4),
        location_country=location_country,
    )
    return score, reasons
