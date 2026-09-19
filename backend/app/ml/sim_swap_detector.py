"""
SIM Swap Detection (FZ-T004).

Synthetic proxy detector for environments without provider SIM-change APIs.
It infers likely SIM swap behavior from abrupt device/IP/provider changes
followed by risky transaction behavior from the same account.
"""
from datetime import datetime, timezone, timedelta
from typing import List, Tuple

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.timeutil import naive_utc
from app.models.transaction import Transaction
import structlog

logger = structlog.get_logger()

LOOKBACK_DAYS = 30
RECENT_BASELINE_HOURS = 72
MIN_RISKY_AMOUNT_ZMW = 1000.0
DEVICE_CHANGE_THRESHOLD = 2


def _normalize(value: str | None) -> str:
    return (value or "").strip().lower()


async def detect_sim_swap(
    db: AsyncSession,
    sender_account: str,
    amount: float,
    device_fingerprint: str | None,
    ip_address: str | None,
    provider: str | None,
    current_timestamp: datetime | None = None,
) -> Tuple[float, List[str]]:
    if not sender_account:
        return 0.0, []

    now = naive_utc(current_timestamp)
    lookback_start = now - timedelta(days=LOOKBACK_DAYS)
    recent_baseline_start = now - timedelta(hours=RECENT_BASELINE_HOURS)

    result = await db.execute(
        select(Transaction)
        .where(
            Transaction.sender_account == sender_account,
            Transaction.created_at >= lookback_start,
            Transaction.created_at < now,
        )
        .order_by(desc(Transaction.created_at))
        .limit(20)
    )
    prior_txs = result.scalars().all()
    if not prior_txs:
        return 0.0, []

    latest_tx = prior_txs[0]
    latest_device = _normalize(latest_tx.device_fingerprint)
    latest_ip = _normalize(latest_tx.ip_address)
    latest_provider = _normalize(latest_tx.provider)
    current_device = _normalize(device_fingerprint)
    current_ip = _normalize(ip_address)
    current_provider = _normalize(provider)

    reasons: List[str] = []
    score = 0.0

    device_changed = bool(current_device and latest_device and current_device != latest_device)
    ip_changed = bool(current_ip and latest_ip and current_ip != latest_ip)
    provider_changed = bool(current_provider and latest_provider and current_provider != latest_provider)

    if device_changed:
        score += 0.3
        reasons.append("SIM swap proxy: account switched to a new device fingerprint")
    if ip_changed:
        score += 0.15
        reasons.append("SIM swap proxy: account access shifted to a new IP address")
    if provider_changed:
        score += 0.15
        reasons.append(
            f"SIM swap proxy: provider changed from {latest_provider or 'unknown'} to {current_provider}"
        )

    if amount >= MIN_RISKY_AMOUNT_ZMW:
        score += 0.1
        reasons.append(f"SIM swap proxy: K{amount:,.0f} transaction immediately follows identity-channel change")

    if latest_tx.created_at >= recent_baseline_start:
        score += 0.1
        reasons.append(
            f"SIM swap proxy: prior account activity exists within {RECENT_BASELINE_HOURS}h, increasing takeover likelihood"
        )

    unique_devices = {
        _normalize(tx.device_fingerprint)
        for tx in prior_txs
        if _normalize(tx.device_fingerprint)
    }
    if current_device:
        unique_devices.add(current_device)
    if len(unique_devices) >= DEVICE_CHANGE_THRESHOLD + 1:
        score += 0.15
        reasons.append(
            f"SIM swap proxy: account used {len(unique_devices)} devices in the last {LOOKBACK_DAYS}d"
        )

    score = min(score, 0.9)
    if score < 0.45 or not reasons:
        return 0.0, []

    logger.info(
        "sim_swap_proxy_detected",
        sender=sender_account,
        score=round(score, 4),
        device_changed=device_changed,
        ip_changed=ip_changed,
        provider_changed=provider_changed,
    )
    return score, reasons
