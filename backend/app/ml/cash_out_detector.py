"""
Cash-Out Pattern Detection (FZ-T052).

Detects mule behavior where funds are rapidly moved through accounts
to convert mobile money to cash via ATM or agent withdrawals.

Pattern: inbound deposit followed quickly by ATM/agent withdrawal.
"""
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Tuple
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.timeutil import naive_utc
from app.models.transaction import Transaction
import structlog

logger = structlog.get_logger()

CASH_OUT_WINDOW_HOURS = 4
CASH_OUT_THRESHOLD_ZMW = 500.0
MIN_INBOUND_ZMW = 200.0


async def detect_cash_out(
    db: AsyncSession,
    sender_account: str,
    receiver_account: str,
    amount: float,
    merchant_category: str | None,
    current_timestamp: datetime | None = None,
) -> Tuple[float, List[str]]:
    reasons: List[str] = []
    score = 0.0

    now = naive_utc(current_timestamp)
    window_start = now - timedelta(hours=CASH_OUT_WINDOW_HOURS)

    if merchant_category == "atm_withdrawal":
        result = await db.execute(
            select(Transaction)
            .where(
                Transaction.receiver_account == sender_account,
                Transaction.created_at >= window_start,
                Transaction.created_at < now,
                Transaction.amount >= MIN_INBOUND_ZMW,
            )
            .order_by(desc(Transaction.created_at))
            .limit(3)
        )
        inbound_txs = result.scalars().all()

        if inbound_txs:
            total_inbound = sum(tx.amount for tx in inbound_txs)
            ratio = amount / max(total_inbound, 1)
            score = min(ratio * 0.5, 0.85)
            reasons.append(
                f"ATM withdrawal of K{amount:.0f} follows K{total_inbound:.0f} "
                f"in inbound transfers within {CASH_OUT_WINDOW_HOURS}h — cash-out pattern"
            )

            logger.info(
                "cash_out_pattern_detected",
                account=sender_account,
                withdrawal=amount,
                inbound_total=total_inbound,
                score=round(score, 4),
            )

    elif amount >= MIN_INBOUND_ZMW:
        inbound_result = await db.execute(
            select(Transaction)
            .where(
                Transaction.receiver_account == sender_account,
                Transaction.amount >= MIN_INBOUND_ZMW,
                Transaction.created_at >= window_start,
                Transaction.created_at < now,
            )
            .order_by(desc(Transaction.created_at))
            .limit(3)
        )
        recent_inbound = inbound_result.scalars().all()

        withdrawal_result = await db.execute(
            select(Transaction)
            .where(
                Transaction.sender_account == sender_account,
                Transaction.merchant_category == "atm_withdrawal",
                Transaction.created_at >= window_start,
                Transaction.created_at < now,
            )
            .order_by(desc(Transaction.created_at))
            .limit(3)
        )
        recent_withdrawals = withdrawal_result.scalars().all()

        if recent_inbound and recent_withdrawals:
            total_in = sum(tx.amount for tx in recent_inbound)
            total_out = sum(tx.amount for tx in recent_withdrawals)
            score = min(total_out / max(total_in, 1) * 0.5, 0.65)
            reasons.append(
                f"Account received K{total_in:.0f} and withdrew K{total_out:.0f}"
                f" via ATM in {CASH_OUT_WINDOW_HOURS}h — cash-out mule pattern"
            )

    return score, reasons
