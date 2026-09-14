import pytest
from unittest.mock import AsyncMock, patch

from app.flora.guard import evaluate_precheck
from app.models.flora import FloraActionType


@pytest.mark.asyncio
async def test_flora_precheck_uses_highest_watcher_risk():
    db = AsyncMock()
    db.execute = AsyncMock()

    with patch(
        "app.flora.guard.evaluate_watchers",
        AsyncMock(return_value=[
            type("W", (), {"name": "velocity_watcher", "risk_score": 0.9, "reasons": ["velocity breach"], "payload": {}})(),
            type("W", (), {"name": "community_watcher", "risk_score": 0.45, "reasons": ["verified scam hit"], "payload": {}})(),
        ]),
    ):
        result = await evaluate_precheck(db, {
            "payload": {
                "risk_level": "medium",
                "amount": 2500,
                "sender_account": "0977123456",
                "receiver_account": "0966789012",
            },
            "risk_score": 0.2,
        })

    assert result.combined_risk == 0.9
    assert result.decision.action_type == FloraActionType.BLOCK
    assert result.watchers[0].name == "velocity_watcher"


@pytest.mark.asyncio
async def test_flora_precheck_allows_low_risk():
    db = AsyncMock()
    db.execute = AsyncMock()

    with patch(
        "app.flora.guard.evaluate_watchers",
        AsyncMock(return_value=[]),
    ):
        result = await evaluate_precheck(db, {
            "payload": {
                "risk_level": "low",
                "amount": 100,
                "sender_account": "0977123456",
                "receiver_account": "0966789012",
            },
            "risk_score": 0.1,
        })

    assert result.combined_risk == 0.1
    assert result.decision.action_type == FloraActionType.ALLOW
