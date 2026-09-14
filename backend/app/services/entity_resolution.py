from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import Optional
import inspect
from app.models.entity import Entity, EntityType, EntityRelationship
from app.models.transaction import Transaction
from app.ml.knowledge_graph import knowledge_graph
import structlog

logger = structlog.get_logger()


async def _scalar_one_or_none(result):
    value = result.scalar_one_or_none()
    if inspect.isawaitable(value):
        return await value
    return value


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
    entity = await _scalar_one_or_none(result)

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

    knowledge_graph.add_node(
        node_id=f"{entity_type.value}:{external_id}",
        node_type=entity_type.value,
        label=display_name or external_id[:20],
        properties=attributes or {},
    )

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
    existing = await _scalar_one_or_none(result)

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

    source = await db.get(Entity, source_id)
    target = await db.get(Entity, target_id)
    if source and target:
        knowledge_graph.add_edge(
            source_id=f"{source.entity_type.value}:{source.external_id}",
            target_id=f"{target.entity_type.value}:{target.external_id}",
            rel_type=relationship_type,
            weight=strength,
        )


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

    if transaction.location_city:
        location = await upsert_entity(
            db, EntityType.LOCATION,
            transaction.location_city,
            display_name=transaction.location_city,
        )
        await link_entities(db, sender_entity.id, location.id, "located_in", 0.5)


async def resolve_osint_entity(
    db: AsyncSession,
    entity_type: EntityType,
    external_id: str,
    display_name: Optional[str] = None,
    attributes: Optional[dict] = None,
) -> Entity:
    entity = await upsert_entity(db, entity_type, external_id, display_name, attributes)
    data_sources = entity.data_sources or []
    if "osint" not in data_sources:
        data_sources.append("osint")
        entity.data_sources = data_sources
    await db.flush()
    return entity
