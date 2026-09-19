"""End-to-end checks that the detection pipeline actually stops scams.

Each test pins a failure that previously let a scam through (or wrongly stopped a
customer): crashes in history detectors, format-based evasion, a decision that never
reached the caller, and self-service privilege on the scam database.
"""
import uuid
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.database import Base, get_db
from app.main import app
from app.models.alert import Alert
from app.models.case import Case
from app.models.community import ReportCategory, ReportStatus, ScamReport
from app.models.entity import Entity, EntityType
from app.models.transaction import RiskLevel, Transaction, TransactionStatus
from app.models.user import User, UserRole

test_engine = create_async_engine(
    "sqlite+aiosqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
)
TestSession = async_sessionmaker(test_engine, expire_on_commit=False)


async def override_get_db():
    async with TestSession() as session:
        yield session


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    app.dependency_overrides[get_db] = override_get_db
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    app.dependency_overrides.pop(get_db, None)


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def _token(client, role: UserRole, email: str) -> str:
    async with TestSession() as db:
        db.add(User(
            id=str(uuid.uuid4()), email=email, hashed_password=hash_password("Pass@1234"),
            full_name=email, role=role,
        ))
        await db.commit()
    login = await client.post("/api/v1/auth/login", json={"email": email, "password": "Pass@1234"})
    return login.json()["access_token"]


def _low_risk_scoring(**overrides):
    result = {
        "fraud_score": 0.1, "anomaly_score": 0.0, "velocity_score": 0.0, "classifier_score": 0.1,
        "risk_level": RiskLevel.LOW, "fraud_reasons": ["No specific flags detected"],
        "processing_time_ms": 1, "recommended_action": "APPROVE - Low risk, proceed normally",
        "model_version": "test",
    }
    result.update(overrides)
    return result


def _payload(**overrides):
    body = {
        "amount": 500.0, "sender_account": "0971234567", "receiver_account": "0961111111",
        "merchant_category": "mobile_money_transfer", "provider": "mtn",
        "device_fingerprint": "dev-a", "ip_address": "1.1.1.1",
        "latitude": -15.4, "longitude": 28.3,
    }
    body.update(overrides)
    return body


@pytest.mark.asyncio
async def test_repeat_transactions_with_geo_history_are_scored_not_500(client):
    token = await _token(client, UserRole.ANALYST, "a@x.zm")
    headers = {"Authorization": f"Bearer {token}"}
    with patch("app.api.v1.transactions.score_transaction", AsyncMock(return_value=_low_risk_scoring())) as mocked:
        first = await client.post("/api/v1/transactions/score", json=_payload(), headers=headers)
        second = await client.post(
            "/api/v1/transactions/score",
            json=_payload(latitude=-12.8, longitude=28.2, device_fingerprint="dev-b", ip_address="2.2.2.2"),
            headers=headers,
        )
    assert first.status_code == 200, first.text
    # Previously: TypeError (naive vs aware datetime) in the history detectors.
    assert second.status_code == 200, second.text
    # ...and the detectors actually fire on the second transaction.
    gap_flags = mocked.await_args.args[0]["_gap_flags"]
    assert "impossible_travel" in gap_flags


@pytest.mark.asyncio
async def test_account_number_formats_are_one_account(client):
    token = await _token(client, UserRole.ANALYST, "a@x.zm")
    headers = {"Authorization": f"Bearer {token}"}
    with patch("app.api.v1.transactions.score_transaction", AsyncMock(return_value=_low_risk_scoring())) as mocked:
        await client.post("/api/v1/transactions/score", json=_payload(sender_account="+260971234567"), headers=headers)
    scored = mocked.await_args.args[0]
    assert scored["sender_account"] == "0971234567"
    async with TestSession() as db:
        tx = (await db.execute(select(Transaction))).scalars().one()
    assert tx.sender_account == "0971234567"


@pytest.mark.asyncio
async def test_flora_block_reaches_the_caller_and_opens_a_case(client):
    token = await _token(client, UserRole.ANALYST, "a@x.zm")
    headers = {"Authorization": f"Bearer {token}"}
    with patch("app.api.v1.transactions.score_transaction", AsyncMock(return_value=_low_risk_scoring())), \
         patch("app.flora.watchers.velocity_engine.check", AsyncMock(return_value=(0.95, ["5+ transactions in 2 minutes"]))):
        resp = await client.post("/api/v1/transactions/score", json=_payload(), headers=headers)
    body = resp.json()
    # ML said LOW, Flora blocked: the response must say so, not "APPROVE".
    assert body["risk_level"] == "critical"
    assert body["recommended_action"].startswith("BLOCK")
    assert body["status"] == "declined"
    assert "5+ transactions in 2 minutes" in body["fraud_reasons"]
    async with TestSession() as db:
        tx = (await db.execute(select(Transaction))).scalars().one()
        assert tx.status == TransactionStatus.DECLINED
        assert (await db.execute(select(Alert))).scalars().first() is not None
        assert (await db.execute(select(Case))).scalars().first() is not None


@pytest.mark.asyncio
async def test_watchers_do_not_double_count_velocity(client):
    token = await _token(client, UserRole.ANALYST, "a@x.zm")
    headers = {"Authorization": f"Bearer {token}"}
    check = AsyncMock(return_value=(0.0, []))
    with patch("app.api.v1.transactions.score_transaction", AsyncMock(return_value=_low_risk_scoring())), \
         patch("app.flora.watchers.velocity_engine.check", check):
        await client.post("/api/v1/transactions/score", json=_payload(), headers=headers)
    assert check.await_args.kwargs.get("record") is False


@pytest.mark.asyncio
async def test_batch_scoring_resolves_entities_and_returns_decision(client):
    token = await _token(client, UserRole.ANALYST, "a@x.zm")
    headers = {"Authorization": f"Bearer {token}"}
    with patch("app.api.v1.transactions.score_transaction", AsyncMock(return_value=_low_risk_scoring())):
        resp = await client.post(
            "/api/v1/transactions/batch", json={"transactions": [_payload(), _payload(amount=700.0)]}, headers=headers
        )
    assert resp.status_code == 200, resp.text
    assert all(r["status"] == "approved" for r in resp.json()["results"])
    async with TestSession() as db:
        entities = (await db.execute(select(Entity).where(Entity.entity_type == EntityType.ACCOUNT))).scalars().all()
    assert {e.external_id for e in entities} == {"0971234567", "0961111111"}


@pytest.mark.asyncio
async def test_verified_report_matches_transactions_in_any_number_format(client):
    token = await _token(client, UserRole.ANALYST, "a@x.zm")
    headers = {"Authorization": f"Bearer {token}"}
    async with TestSession() as db:
        db.add(ScamReport(
            id=str(uuid.uuid4()), phone_number="260961111111", category=ReportCategory.IMPERSONATION,
            description="verified", status=ReportStatus.VERIFIED,
        ))
        await db.commit()
    # Lookup by a different format than the one stored.
    lookup = await client.get("/api/v1/community/lookup/0961111111")
    assert lookup.json()["verified_count"] == 1
    lookup = await client.get("/api/v1/community/lookup/%2B260961111111")
    assert lookup.json()["verified_count"] == 1

    with patch("app.api.v1.transactions.score_transaction", AsyncMock(return_value=_low_risk_scoring())) as mocked:
        await client.post("/api/v1/transactions/score", json=_payload(receiver_account="+260 96 1111111"), headers=headers)
    assert mocked.await_args.args[0]["_community_flags"]["is_flagged"] is True


@pytest.mark.asyncio
async def test_confirming_fraud_declines_held_tx_and_flags_receiver(client):
    token = await _token(client, UserRole.ANALYST, "a@x.zm")
    headers = {"Authorization": f"Bearer {token}"}
    held = _low_risk_scoring(fraud_score=0.8, risk_level=RiskLevel.HIGH)
    with patch("app.api.v1.transactions.score_transaction", AsyncMock(return_value=held)):
        await client.post("/api/v1/transactions/score", json=_payload(), headers=headers)
    async with TestSession() as db:
        tx = (await db.execute(select(Transaction))).scalars().one()
        alert = (await db.execute(select(Alert))).scalars().one()
        assert tx.status == TransactionStatus.UNDER_REVIEW

    resp = await client.post(
        f"/api/v1/alerts/{alert.id}/resolve",
        json={"status": "resolved_fraud"}, headers=headers,
    )
    assert resp.status_code == 200, resp.text
    async with TestSession() as db:
        tx = (await db.execute(select(Transaction))).scalars().one()
        assert tx.status == TransactionStatus.DECLINED
        receiver = (await db.execute(select(Entity).where(Entity.external_id == "0961111111"))).scalars().one()
        assert receiver.is_flagged is True

    # The next transaction to that account is now caught even with a clean ML score.
    with patch("app.api.v1.transactions.score_transaction", AsyncMock(return_value=_low_risk_scoring())) as mocked:
        await client.post("/api/v1/transactions/score", json=_payload(sender_account="0972222222"), headers=headers)
    assert mocked.await_args.args[0]["_community_flags"]["is_flagged"] is True


@pytest.mark.asyncio
async def test_self_registered_users_cannot_moderate_or_label(client):
    reg = await client.post("/api/v1/auth/register", json={
        "email": "scammer@x.zm", "password": "Password@123", "full_name": "S", "tenant_id": "someone-elses-tenant",
    })
    assert reg.status_code == 201
    assert reg.json()["role"] == "viewer"
    assert reg.json()["tenant_id"] is None
    login = await client.post("/api/v1/auth/login", json={"email": "scammer@x.zm", "password": "Password@123"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    report_id = str(uuid.uuid4())
    async with TestSession() as db:
        db.add(ScamReport(
            id=report_id, phone_number="0961111111", category=ReportCategory.PHISHING,
            description="pending", status=ReportStatus.PENDING,
        ))
        await db.commit()
    resp = await client.patch(
        f"/api/v1/community/moderation/reports/{report_id}", json={"status": "rejected"}, headers=headers
    )
    assert resp.status_code == 403
    assert (await client.get("/api/v1/screenshots/stats", headers=headers)).status_code == 403


@pytest.mark.asyncio
async def test_tenantless_user_does_not_see_other_tenants_transactions(client):
    from app.models.tenant import Tenant
    tenant_id = str(uuid.uuid4())
    async with TestSession() as db:
        db.add(Tenant(id=tenant_id, name="Bank", slug="bank", api_key="k", is_active=True))
        await db.flush()
        db.add(Transaction(
            amount=10, sender_account="0971", receiver_account="0972", tenant_id=tenant_id,
            status=TransactionStatus.APPROVED,
        ))
        await db.commit()
    token = await _token(client, UserRole.VIEWER, "v@x.zm")
    resp = await client.get("/api/v1/transactions", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json() == []
