from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, and_
from typing import List, Optional
from app.database import get_db
from app.models.entity import Entity, EntityType, EntityRelationship
from app.models.user import User
from app.schemas.entity import EntityRead, EntityGraph
from app.ml.graph_analyzer import graph_analyzer
from app.core.auth import get_current_user

router = APIRouter(prefix="/entities", tags=["Entities"])


@router.get("", response_model=List[EntityRead])
async def list_entities(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, le=200),
    entity_type: Optional[EntityType] = None,
    flagged_only: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = select(Entity).order_by(desc(Entity.risk_score), desc(Entity.transaction_count)).offset(skip).limit(limit)
    if entity_type:
        q = q.where(Entity.entity_type == entity_type)
    if flagged_only:
        q = q.where(Entity.is_flagged == True)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/{entity_id}", response_model=EntityRead)
async def get_entity(
    entity_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Entity).where(Entity.id == entity_id))
    entity = result.scalar_one_or_none()
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")
    return entity


@router.get("/{entity_id}/network", response_model=dict)
async def get_entity_network(
    entity_id: str,
    depth: int = Query(2, ge=1, le=3),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Entity).where(Entity.id == entity_id))
    entity = result.scalar_one_or_none()
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")

    network = graph_analyzer.get_network_for_entity(entity.external_id, depth=depth)
    return {
        "entity_id": entity_id,
        "external_id": entity.external_id,
        **network,
    }


@router.get("/{entity_id}/relationships", response_model=List[dict])
async def get_entity_relationships(
    entity_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(EntityRelationship).where(
            (EntityRelationship.source_entity_id == entity_id) |
            (EntityRelationship.target_entity_id == entity_id)
        )
    )
    rels = result.scalars().all()
    return [
        {
            "id": r.id,
            "source": r.source_entity_id,
            "target": r.target_entity_id,
            "type": r.relationship_type,
            "strength": r.strength,
        }
        for r in rels
    ]
