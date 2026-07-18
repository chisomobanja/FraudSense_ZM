import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.entity import Entity, EntityType, EntityRelationship
from app.models.transaction import Transaction


@pytest.fixture
def mock_db():
    db = AsyncMock(spec=AsyncSession)
    db.flush = AsyncMock()
    return db


@pytest.mark.asyncio
async def test_upsert_entity_creates_new(mock_db):
    mock_db.execute.return_value.scalar_one_or_none.return_value = None

    from app.services.entity_resolution import upsert_entity
    entity = await upsert_entity(
        mock_db,
        EntityType.ACCOUNT,
        "0977123456",
        display_name="Alice",
        adjust_volume=500.0,
    )

    assert entity.entity_type == EntityType.ACCOUNT
    assert entity.external_id == "0977123456"
    assert entity.display_name == "Alice"
    assert entity.transaction_count == 1
    assert entity.total_volume == 500.0
    mock_db.add.assert_called_once()


@pytest.mark.asyncio
async def test_upsert_entity_updates_existing(mock_db):
    existing = Entity(
        entity_type=EntityType.ACCOUNT,
        external_id="0977123456",
        display_name="Alice",
        transaction_count=5,
        total_volume=1000.0,
    )
    mock_db.execute.return_value.scalar_one_or_none.return_value = existing

    from app.services.entity_resolution import upsert_entity
    entity = await upsert_entity(
        mock_db,
        EntityType.ACCOUNT,
        "0977123456",
        display_name="Alice B.",
        adjust_volume=500.0,
    )

    assert entity.transaction_count == 6
    assert entity.total_volume == 1500.0
    assert entity.display_name == "Alice B."
    mock_db.add.assert_not_called()


@pytest.mark.asyncio
async def test_link_entities_creates_new(mock_db):
    mock_db.execute.return_value.scalar_one_or_none.return_value = None

    from app.services.entity_resolution import link_entities
    await link_entities(mock_db, "src-id", "tgt-id", "transacts_with", 1.0)

    mock_db.add.assert_called_once()
    rel = mock_db.add.call_args[0][0]
    assert rel.source_entity_id == "src-id"
    assert rel.target_entity_id == "tgt-id"
    assert rel.relationship_type == "transacts_with"
    assert rel.strength == 1.0


@pytest.mark.asyncio
async def test_link_entities_updates_strength(mock_db):
    existing = EntityRelationship(
        source_entity_id="src-id",
        target_entity_id="tgt-id",
        relationship_type="transacts_with",
        strength=0.5,
    )
    mock_db.execute.return_value.scalar_one_or_none.return_value = existing

    from app.services.entity_resolution import link_entities
    await link_entities(mock_db, "src-id", "tgt-id", "transacts_with", 1.0)

    assert existing.strength == pytest.approx(0.6, abs=0.01)
    mock_db.add.assert_not_called()
