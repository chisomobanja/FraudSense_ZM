import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch


@pytest.mark.asyncio
async def test_velocity_no_breach():
    mock_redis = AsyncMock()
    mock_redis.zremrangebyscore = AsyncMock()
    mock_redis.zadd = AsyncMock()
    mock_redis.expire = AsyncMock()
    mock_redis.zcard = AsyncMock(return_value=1)

    with patch("app.ml.velocity_engine.get_redis", return_value=mock_redis):
        from app.ml.velocity_engine import VelocityEngine
        engine = VelocityEngine()
        score, reasons = await engine.check("0977123456", 500.0, 1700000000.0)
        assert score == 0.0
        assert len(reasons) == 0


@pytest.mark.asyncio
async def test_velocity_breach_detected():
    mock_redis = AsyncMock()
    mock_redis.zremrangebyscore = AsyncMock()
    mock_redis.zadd = AsyncMock()
    mock_redis.expire = AsyncMock()
    mock_redis.zcard = AsyncMock(return_value=8)

    with patch("app.ml.velocity_engine.get_redis", return_value=mock_redis):
        from app.ml.velocity_engine import VelocityEngine
        engine = VelocityEngine()
        score, reasons = await engine.check("0977123456", 500.0, 1700000000.0)
        assert score > 0.0
        assert len(reasons) > 0


@pytest.mark.asyncio
async def test_velocity_redis_failure_graceful():
    with patch("app.ml.velocity_engine.get_redis", side_effect=Exception("Redis down")):
        from app.ml.velocity_engine import VelocityEngine
        engine = VelocityEngine()
        score, reasons = await engine.check("0977123456", 500.0, 1700000000.0)
        assert score == 0.0
        assert reasons == []


@pytest.mark.asyncio
async def test_velocity_peek_does_not_record():
    mock_redis = AsyncMock()
    mock_redis.zremrangebyscore = AsyncMock()
    mock_redis.zadd = AsyncMock()
    mock_redis.expire = AsyncMock()
    mock_redis.zcard = AsyncMock(return_value=1)

    with patch("app.ml.velocity_engine.get_redis", return_value=mock_redis):
        from app.ml.velocity_engine import VelocityEngine
        await VelocityEngine().check("0977123456", 500.0, 1700000000.0, record=False)
    mock_redis.zadd.assert_not_called()
