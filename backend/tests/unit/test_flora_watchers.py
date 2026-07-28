import pytest
from unittest.mock import AsyncMock, patch

from app.flora.watchers import evaluate_watchers


@pytest.mark.asyncio
async def test_flora_watchers_collect_multiple_signals():
    db = AsyncMock()
    db.execute = AsyncMock()

    mock_community = {
        "is_flagged": True,
        "boost": 0.45,
        "reasons": ["verified scam hit"],
        "categories": ["impersonation"],
        "report_count": 2,
    }

    with patch("app.flora.watchers.velocity_engine.check", AsyncMock(return_value=(0.9, ["velocity breach"]))), \
         patch("app.flora.watchers.graph_analyzer.score_account", return_value=(0.75, ["graph centrality"])), \
         patch("app.flora.watchers.check_community_reports", AsyncMock(return_value=mock_community)), \
         patch("app.flora.watchers.drift_detector.get_latest_report", return_value={"drift_score": 0.3, "recommendation": "retrain_recommended", "drifted_features": ["amount"]}):
        results = await evaluate_watchers(db, {
            "payload": {
                "sender_account": "0977123456",
                "receiver_account": "0966123456",
                "amount": 5000,
            }
        })

    names = {r.name for r in results}
    assert "velocity_watcher" in names
    assert "graph_watcher" in names
    assert "community_watcher" in names
    assert "drift_watcher" in names


@pytest.mark.asyncio
async def test_flora_watchers_return_empty_on_no_signals():
    db = AsyncMock()
    db.execute = AsyncMock()

    with patch("app.flora.watchers.velocity_engine.check", AsyncMock(return_value=(0.0, []))), \
         patch("app.flora.watchers.graph_analyzer.score_account", return_value=(0.0, [])), \
         patch("app.flora.watchers.check_community_reports", AsyncMock(return_value={"is_flagged": False, "boost": 0.0, "reasons": []})), \
         patch("app.flora.watchers.drift_detector.get_latest_report", return_value=None):
        results = await evaluate_watchers(db, {
            "payload": {
                "sender_account": "0977123456",
                "receiver_account": "0966123456",
                "amount": 100,
            }
        })

    assert results == []
