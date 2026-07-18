from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import Optional
from app.models.entity import Entity, EntityType, EntityRelationship
from app.models.transaction import Transaction
import structlog

logger = structlog.get_logger()


async def upsert_entity(
    db: AsyncSession,
    entity_type: EntityType,
    external_id: str,
    display_name: Optional[str] = None,
    attributes: Optional[dict] = None,
    adjust_volume: float = 0.0,
) -> Entity:
    result = await db.execute(
        select(Entity).where(
            and_(Entity.entity_type == entity_type, Entity.external_id == external_id)
        )
    )
    entity = result.scalar_one_or_none()

    if entity:
        entity.transaction_count += 1
        entity.total_volume += adjust_volume
        if display_name:
            entity.display_name = display_name
    else:
        entity = Entity(
            entity_type=entity_type,
            external_id=external_id,
            display_name=display_name,
            attributes=attributes or {},
            transaction_count=1,
            total_volume=adjust_volume,
        )
        db.add(entity)

    await db.flush()
    return entity


async def link_entities(
    db: AsyncSession,
    source_id: str,
    target_id: str,
    relationship_type: str,
    strength: float = 1.0,
):
    result = await db.execute(
        select(EntityRelationship).where(
            and_(
                EntityRelationship.source_entity_id == source_id,
                EntityRelationship.target_entity_id == target_id,
                EntityRelationship.relationship_type == relationship_type,
            )
        )
    )
    existing = result.scalar_one_or_none()

    if existing:
        existing.strength = min(existing.strength + strength * 0.1, 1.0)
    else:
        rel = EntityRelationship(
            source_entity_id=source_id,
            target_entity_id=target_id,
            relationship_type=relationship_type,
            strength=strength,
        )
        db.add(rel)
    await db.flush()


async def resolve_transaction_entities(db: AsyncSession, transaction: Transaction):
    sender_entity = await upsert_entity(
        db,
        EntityType.ACCOUNT,
        transaction.sender_account,
        display_name=transaction.sender_name,
        adjust_volume=transaction.amount,
    )
    receiver_entity = await upsert_entity(
        db,
        EntityType.ACCOUNT,
        transaction.receiver_account,
        display_name=transaction.receiver_name,
    )

    await link_entities(db, sender_entity.id, receiver_entity.id, "transacts_with", 1.0)

    if transaction.device_fingerprint:
        device = await upsert_entity(db, EntityType.DEVICE, transaction.device_fingerprint)
        await link_entities(db, sender_entity.id, device.id, "uses_device", 1.0)

    if transaction.ip_address:
        ip = await upsert_entity(db, EntityType.IP_ADDRESS, transaction.ip_address)
        await link_entities(db, sender_entity.id, ip.id, "accessed_from", 1.0)
