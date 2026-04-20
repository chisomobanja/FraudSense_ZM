from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
from app.models.entity import EntityType


class EntityRead(BaseModel):
    id: str
    entity_type: EntityType
    external_id: str
    display_name: Optional[str] = None
    risk_score: float
    is_flagged: bool
    transaction_count: int
    total_volume: float
    attributes: Optional[Dict[str, Any]] = None
    first_seen: datetime
    last_seen: datetime

    model_config = {"from_attributes": True}


class EntityRelationshipRead(BaseModel):
    id: str
    source_entity_id: str
    target_entity_id: str
    relationship_type: str
    strength: float
    created_at: datetime

    model_config = {"from_attributes": True}


class EntityGraph(BaseModel):
    nodes: List[Dict[str, Any]]
    edges: List[Dict[str, Any]]
    center_entity_id: str
