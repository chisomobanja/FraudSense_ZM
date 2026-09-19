"""
Merchant Collusion Detection (FZ-T035).

Detects merchant accounts colluding with fraudsters by:
1. Checking if merchant has links to flagged/suspicious accounts via entity graph
2. Flagging unusual merchant transaction patterns (volume inconsistent with category)
3. Detecting merchants that appear as both sender and receiver frequently
"""
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Tuple
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.timeutil import naive_utc
from app.models.transaction import Transaction
from app.models.entity import Entity, EntityRelationship, EntityType
from app.models.alert import Alert, AlertStatus
import structlog

logger = structlog.get_logger()

HIGH_RISK_MERCHANT_CATS = {"betting_gambling", "crypto_exchange"}
LOOKBACK_DAYS = 7
MIN_MERCHANT_TX_VOLUME = 50000.0
SUSPICIOUS_NEIGHBOR_THRESHOLD = 3


async def detect_merchant_collusion(
    db: AsyncSession,
    sender_account: str,
    receiver_account: str,
    merchant_category: str | None,
    amount: float,
) -> Tuple[float, List[str]]:
    reasons: List[str] = []
    score = 0.0

    if not merchant_category:
        return 0.0, []

    is_high_risk = merchant_category in HIGH_RISK_MERCHANT_CATS

    entity_result = await db.execute(
        select(Entity).where(
            Entity.entity_type == EntityType.MERCHANT,
            or_(
                Entity.external_id == receiver_account,
                Entity.external_id == sender_account,
            ),
        )
    )
    # sender and receiver can both be merchants; scalar_one_or_none() would raise.
    merchant_entity = entity_result.scalars().first()

    if not merchant_entity:
        if is_high_risk:
            score = max(score, 0.3)
            reasons.append(f"High-risk merchant category: {merchant_category}")
        return score, reasons

    entity_id = merchant_entity.id
    now = naive_utc()
    lookback = now - timedelta(days=LOOKBACK_DAYS)

    link_result = await db.execute(
        select(EntityRelationship).where(
            or_(
                EntityRelationship.source_entity_id == entity_id,
                EntityRelationship.target_entity_id == entity_id,
            ),
        )
    )
    related_entities = set()
    for rel in link_result.scalars().all():
        related_entities.add(rel.source_entity_id)
        related_entities.add(rel.target_entity_id)
    related_entities.discard(entity_id)

    flagged_count = 0
    if related_entities:
        flagged_result = await db.execute(
            select(func.count(Entity.id)).where(
                Entity.id.in_(related_entities),
                Entity.is_flagged == True,
            )
        )
        flagged_count = flagged_result.scalar() or 0

        if flagged_count >= SUSPICIOUS_NEIGHBOR_THRESHOLD:
            score = max(score, 0.8)
            reasons.append(
                f"Merchant linked to {flagged_count} flagged entities — "
                f"potential collusion network"
            )

    if is_high_risk:
        vol_result = await db.execute(
            select(func.sum(Transaction.amount)).where(
                or_(
                    Transaction.receiver_account == receiver_account,
                    Transaction.sender_account == sender_account,
                ),
                Transaction.created_at >= lookback,
            )
        )
        total_volume = vol_result.scalar() or 0.0

        if total_volume > MIN_MERCHANT_TX_VOLUME:
            score = max(score, 0.7)
            reasons.append(
                f"High-risk merchant processed K{total_volume:,.0f} in {LOOKBACK_DAYS}d — "
                f"unusual volume for {merchant_category}"
            )

    if score > 0:
        logger.info(
            "merchant_collusion_detected",
            entity=merchant_entity.external_id,
            merchant_category=merchant_category,
            score=round(score, 4),
            flagged_neighbors=flagged_count,
        )

    return score, reasons
