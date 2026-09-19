"""
Bulk SIM Account Fabrication Detection (FZ-T055).

Synthetic proxy detector for environments without SIM registration APIs.
Looks for many distinct accounts sharing the same device/IP and showing
sequential-number patterns consistent with mass account fabrication.
"""
from datetime import datetime, timezone, timedelta
from typing import List, Tuple
import re

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.timeutil import naive_utc
from app.models.transaction import Transaction
import structlog

logger = structlog.get_logger()

LOOKBACK_DAYS = 14
MIN_SHARED_ACCOUNTS = 3
SEQUENTIAL_ACCOUNT_THRESHOLD = 3


def _digits(value: str | None) -> str:
    return "".join(ch for ch in (value or "") if ch.isdigit())


def _has_sequential_cluster(accounts: List[str]) -> bool:
    numeric_accounts = sorted({int(a[-6:]) for a in accounts if len(a) >= 6 and a.isdigit()})
    if len(numeric_accounts) < SEQUENTIAL_ACCOUNT_THRESHOLD:
        return False

    streak = 1
    for idx in range(1, len(numeric_accounts)):
        if numeric_accounts[idx] - numeric_accounts[idx - 1] == 1:
            streak += 1
            if streak >= SEQUENTIAL_ACCOUNT_THRESHOLD:
                return True
        else:
            streak = 1
    return False


async def detect_bulk_sim_fabrication(
    db: AsyncSession,
    sender_account: str,
    device_fingerprint: str | None,
    ip_address: str | None,
    current_timestamp: datetime | None = None,
) -> Tuple[float, List[str]]:
    if not sender_account or (not device_fingerprint and not ip_address):
        return 0.0, []

    now = naive_utc(current_timestamp)
    lookback = now - timedelta(days=LOOKBACK_DAYS)

    clauses = []
    if device_fingerprint:
        clauses.append(Transaction.device_fingerprint == device_fingerprint)
    if ip_address:
        clauses.append(Transaction.ip_address == ip_address)

    result = await db.execute(
        select(Transaction)
        .where(
            Transaction.created_at >= lookback,
            Transaction.created_at < now,
            or_(*clauses),
        )
        .order_by(Transaction.created_at.desc())
        .limit(200)
    )
    txs = result.scalars().all()
    if not txs:
        return 0.0, []

    accounts = sorted({_digits(tx.sender_account) for tx in txs if _digits(tx.sender_account)})
    shared_accounts = len(set(accounts))
    reasons: List[str] = []
    score = 0.0

    if shared_accounts >= MIN_SHARED_ACCOUNTS:
        score += min(0.2 * (shared_accounts - 1), 0.45)
        reasons.append(
            f"Bulk SIM proxy: {shared_accounts} sender accounts share device/IP infrastructure in {LOOKBACK_DAYS}d"
        )

    if _has_sequential_cluster(accounts):
        score += 0.25
        reasons.append("Bulk SIM proxy: sequential account numbering suggests batch-issued SIM identities")

    low_history_accounts = 0
    unique_accounts = list(set(accounts))
    for account in unique_accounts[:12]:
        account_result = await db.execute(
            select(Transaction.id).where(
                Transaction.sender_account.like(f"%{account[-6:]}"),
                Transaction.created_at >= lookback,
            )
        )
        tx_count = len(account_result.all())
        if tx_count <= 2:
            low_history_accounts += 1

    if low_history_accounts >= MIN_SHARED_ACCOUNTS:
        score += 0.2
        reasons.append(
            f"Bulk SIM proxy: {low_history_accounts} linked accounts show minimal organic history before activity"
        )

    score = min(score, 0.85)
    if score < 0.45 or not reasons:
        return 0.0, []

    logger.info(
        "bulk_sim_fabrication_detected",
        sender=sender_account,
        shared_accounts=shared_accounts,
        score=round(score, 4),
    )
    return score, reasons
