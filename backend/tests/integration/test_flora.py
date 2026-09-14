import uuid
from datetime import datetime, timezone, timedelta

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db
from app.models.user import User, UserRole
from app.models.tenant import Tenant
from app.models.flora import (
    FloraDeployment,
    FloraDeploymentStatus,
    FloraDeploymentType,
    FloraEnrollmentToken,
    FloraEnrollmentStatus,
    FloraAgent,
    FloraAgentStatus,
    FloraEnrollmentAudit,
)
from app.core.security import hash_password

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(TEST_DB_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestSession = async_sessionmaker(test_engine, expire_on_commit=False)


async def override_get_db():
    async with TestSession() as session:
        yield session


app.dependency_overrides[get_db] = override_get_db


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
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _create_tenant(db, name: str, slug: str) -> Tenant:
    tenant = Tenant(
        id=str(uuid.uuid4()),
        name=name,
        slug=slug,
        api_key=f"test_api_key_{slug}",
        is_active=True,
    )
    db.add(tenant)
    await db.commit()
    await db.refresh(tenant)
    return tenant


async def _create_user(db, email: str, role: UserRole, tenant_id: str | None = None) -> User:
    user = User(
        id=str(uuid.uuid4()),
        email=email,
        hashed_password=hash_password("Test@1234"),
        full_name=f"Test {role.value}",
        role=role,
        tenant_id=tenant_id,
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def _login(client, email: str) -> str:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": "Test@1234"})
    return resp.json()["access_token"]


@pytest.mark.asyncio
async def test_flora_status_endpoint(client):
    async with TestSession() as db:
        await _create_user(db, "flora_admin@test.zm", UserRole.SUPER_ADMIN)
    token = await _login(client, "flora_admin@test.zm")
    response = await client.get(
        "/api/v1/flora/status",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "deployments" in data
    assert "agents" in data
    assert "policies" in data
    assert "counters" in data


@pytest.mark.asyncio
async def test_flora_policy_creation(client):
    async with TestSession() as db:
        await _create_user(db, "flora_pol@test.zm", UserRole.SUPER_ADMIN)
    token = await _login(client, "flora_pol@test.zm")
    response = await client.post(
        "/api/v1/flora/policies",
        json={
            "name": "Test Policy",
            "description": "Integration test",
            "scope": {"deployment": "normal"},
            "initial_rules": {"risk": {"high": 0.7}},
            "thresholds": {"fraud_score_high": 0.7},
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Test Policy"


@pytest.mark.asyncio
async def test_enrollment_token_lifecycle(client):
    async with TestSession() as db:
        await _create_user(db, "flora_enroll@test.zm", UserRole.SUPER_ADMIN)
        tenant = await _create_tenant(db, "Enroll Tenant", "enroll-tenant")
        deployment = FloraDeployment(
            id=str(uuid.uuid4()),
            tenant_id=tenant.id,
            name="Test Deployment",
            deployment_type=FloraDeploymentType.AGENT,
            status=FloraDeploymentStatus.ACTIVE,
        )
        db.add(deployment)
        await db.commit()

    token = await _login(client, "flora_enroll@test.zm")

    # Create enrollment token
    create_resp = await client.post(
        "/api/v1/flora/enrollments",
        json={
            "tenant_id": tenant.id,
            "deployment_id": deployment.id,
            "label": "Test Enrollment",
            "max_uses": 2,
            "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert create_resp.status_code == 201
    enrollment = create_resp.json()
    assert enrollment["status"] == "active"
    assert enrollment["max_uses"] == 2
    assert enrollment["use_count"] == 0
    assert enrollment["label"] == "Test Enrollment"
    assert enrollment["token"].startswith("flora_enroll_")
    assert enrollment["created_by"] is not None

    # Redeem enrollment token (first use)
    redeem_resp = await client.post(
        "/api/v1/flora/enrollments/redeem",
        json={
            "token": enrollment["token"],
            "name": "Test Agent 1",
            "agent_type": "transaction_watcher",
            "version": "1.0.0",
            "capabilities": ["transaction_scoring"],
            "config": {"mode": "watch"},
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert redeem_resp.status_code == 201
    agent = redeem_resp.json()
    assert agent["agent_key"].startswith("flora_")
    assert agent["agent_secret"] is not None  # durable credentials issued
    assert agent["agent_auth_token"] is not None
    assert agent["status"] == "online"

    # Check use count incremented
    list_resp = await client.get(
        "/api/v1/flora/enrollments",
        headers={"Authorization": f"Bearer {token}"},
    )
    updated = [e for e in list_resp.json() if e["id"] == enrollment["id"]][0]
    assert updated["use_count"] == 1

    # Second redeem should succeed (max_uses=2)
    redeem2 = await client.post(
        "/api/v1/flora/enrollments/redeem",
        json={
            "token": enrollment["token"],
            "name": "Test Agent 2",
            "agent_type": "transaction_watcher",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert redeem2.status_code == 201

    # Third redeem should fail (max_uses reached)
    redeem3 = await client.post(
        "/api/v1/flora/enrollments/redeem",
        json={
            "token": enrollment["token"],
            "name": "Test Agent 3",
            "agent_type": "transaction_watcher",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert redeem3.status_code == 400
    assert "maximum uses" in redeem3.json()["detail"].lower()

    # Revoke the token
    revoke_resp = await client.post(
        f"/api/v1/flora/enrollments/{enrollment['id']}/revoke",
        json={"reason": "Testing revocation"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert revoke_resp.status_code == 200
    assert revoke_resp.json()["status"] == "revoked"

    # Double revoke should fail
    revoke2 = await client.post(
        f"/api/v1/flora/enrollments/{enrollment['id']}/revoke",
        json={"reason": "Already revoked"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert revoke2.status_code == 400

    # Check audit trail
    audit_resp = await client.get(
        f"/api/v1/flora/enrollments/{enrollment['id']}/audit",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert audit_resp.status_code == 200
    audits = audit_resp.json()
    actions = [a["action"] for a in audits]
    assert "created" in actions
    assert "redeemed" in actions
    assert "revoked" in actions


@pytest.mark.asyncio
async def test_enrollment_token_expiry(client):
    async with TestSession() as db:
        await _create_user(db, "flora_exp@test.zm", UserRole.SUPER_ADMIN)
    token = await _login(client, "flora_exp@test.zm")

    # Create already-expired token
    create_resp = await client.post(
        "/api/v1/flora/enrollments",
        json={
            "label": "Expired Token",
            "expires_at": (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(),
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    t = create_resp.json()

    # Redeem should fail
    redeem_resp = await client.post(
        "/api/v1/flora/enrollments/redeem",
        json={"token": t["token"], "name": "Expired Agent", "agent_type": "watcher"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert redeem_resp.status_code == 400


@pytest.mark.asyncio
async def test_agent_authentication(client):
    async with TestSession() as db:
        await _create_user(db, "flora_auth@test.zm", UserRole.SUPER_ADMIN)
    token = await _login(client, "flora_auth@test.zm")

    # Register agent
    reg_resp = await client.post(
        "/api/v1/flora/agents/register",
        json={
            "name": "Auth Test Agent",
            "agent_type": "watcher",
            "capabilities": ["heartbeat"],
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert reg_resp.status_code == 201
    agent = reg_resp.json()

    # Authenticate with valid credentials
    auth_resp = await client.post(
        "/api/v1/flora/agents/auth",
        json={"agent_key": agent["agent_key"], "agent_secret": agent["agent_secret"]},
    )
    assert auth_resp.status_code == 200
    auth_data = auth_resp.json()
    assert auth_data["agent_key"] == agent["agent_key"]
    assert auth_data["agent_auth_token"] == agent["agent_auth_token"]

    # Authenticate with invalid secret
    bad_auth = await client.post(
        "/api/v1/flora/agents/auth",
        json={"agent_key": agent["agent_key"], "agent_secret": "wrong_secret"},
    )
    assert bad_auth.status_code == 403

    # Rotate secret
    rotate_resp = await client.post(
        "/api/v1/flora/agents/rotate-secret",
        json={"agent_key": agent["agent_key"], "agent_secret": agent["agent_secret"]},
    )
    assert rotate_resp.status_code == 200
    rotated = rotate_resp.json()
    assert rotated["new_agent_secret"] != agent["agent_secret"]
    assert rotated["new_agent_auth_token"] is not None

    # Old secret no longer works
    old_auth = await client.post(
        "/api/v1/flora/agents/auth",
        json={"agent_key": agent["agent_key"], "agent_secret": agent["agent_secret"]},
    )
    assert old_auth.status_code == 403

    # New secret works
    new_auth = await client.post(
        "/api/v1/flora/agents/auth",
        json={"agent_key": agent["agent_key"], "agent_secret": rotated["new_agent_secret"]},
    )
    assert new_auth.status_code == 200


@pytest.mark.asyncio
async def test_agent_heartbeat_and_disconnect(client):
    async with TestSession() as db:
        await _create_user(db, "flora_hb@test.zm", UserRole.SUPER_ADMIN)
    token = await _login(client, "flora_hb@test.zm")

    # Register agent via enrollment redeem
    create_resp = await client.post(
        "/api/v1/flora/enrollments",
        json={"label": "HB Test"},
        headers={"Authorization": f"Bearer {token}"},
    )
    enroll = create_resp.json()

    redeem = await client.post(
        "/api/v1/flora/enrollments/redeem",
        json={"token": enroll["token"], "name": "HB Agent", "agent_type": "watcher"},
        headers={"Authorization": f"Bearer {token}"},
    )
    agent = redeem.json()

    # Heartbeat
    hb_resp = await client.post(
        f"/api/v1/flora/agents/{agent['id']}/heartbeat",
        json={"status": "online", "health_score": 0.95, "details": {"test": True}},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert hb_resp.status_code == 200
    assert hb_resp.json()["status"] == "online"
    assert hb_resp.json()["health_score"] == 0.95

    # Disconnect
    disconnect_resp = await client.post(
        f"/api/v1/flora/agents/{agent['id']}/disconnect",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert disconnect_resp.status_code == 200
    assert disconnect_resp.json()["status"] == "offline"
    assert disconnect_resp.json()["has_auth_token"] is True


@pytest.mark.asyncio
async def test_tenant_isolation(client):
    """Users in different tenants should not see each other's Flora resources."""
    async with TestSession() as db:
        tenant_a = await _create_tenant(db, "Tenant A", "tenant-a")
        tenant_b = await _create_tenant(db, "Tenant B", "tenant-b")
        user_a = await _create_user(db, "admin_a@test.zm", UserRole.ADMIN, tenant_a.id)
        user_b = await _create_user(db, "admin_b@test.zm", UserRole.ADMIN, tenant_b.id)
        # Create a deployment each
        db.add(FloraDeployment(id=str(uuid.uuid4()), tenant_id=tenant_a.id, name="Deploy A", deployment_type=FloraDeploymentType.AGENT, status=FloraDeploymentStatus.ACTIVE))
        db.add(FloraDeployment(id=str(uuid.uuid4()), tenant_id=tenant_b.id, name="Deploy B", deployment_type=FloraDeploymentType.AGENT, status=FloraDeploymentStatus.ACTIVE))
        await db.commit()

    token_a = await _login(client, "admin_a@test.zm")
    token_b = await _login(client, "admin_b@test.zm")

    # Each should only see their own deployment
    resp_a = await client.get("/api/v1/flora/deployments", headers={"Authorization": f"Bearer {token_a}"})
    names_a = [d["name"] for d in resp_a.json()]
    assert "Deploy A" in names_a
    assert "Deploy B" not in names_a

    resp_b = await client.get("/api/v1/flora/deployments", headers={"Authorization": f"Bearer {token_b}"})
    names_b = [d["name"] for d in resp_b.json()]
    assert "Deploy B" in names_b
    assert "Deploy A" not in names_b


@pytest.mark.asyncio
async def test_tenant_isolation_enrollment_tokens(client):
    async with TestSession() as db:
        tenant_a = await _create_tenant(db, "Token Tenant A", "token-a")
        tenant_b = await _create_tenant(db, "Token Tenant B", "token-b")
        await _create_user(db, "token_a@test.zm", UserRole.ADMIN, tenant_a.id)
        await _create_user(db, "token_b@test.zm", UserRole.ADMIN, tenant_b.id)
        db.add(FloraEnrollmentToken(
            id=str(uuid.uuid4()), tenant_id=tenant_a.id, token="flora_enroll_token_a",
            label="Token A", status=FloraEnrollmentStatus.ACTIVE,
        ))
        db.add(FloraEnrollmentToken(
            id=str(uuid.uuid4()), tenant_id=tenant_b.id, token="flora_enroll_token_b",
            label="Token B", status=FloraEnrollmentStatus.ACTIVE,
        ))
        await db.commit()

    token_a = await _login(client, "token_a@test.zm")
    token_b = await _login(client, "token_b@test.zm")

    resp_a = await client.get("/api/v1/flora/enrollments", headers={"Authorization": f"Bearer {token_a}"})
    labels_a = [e["label"] for e in resp_a.json()]
    assert "Token A" in labels_a
    assert "Token B" not in labels_a

    resp_b = await client.get("/api/v1/flora/enrollments", headers={"Authorization": f"Bearer {token_b}"})
    labels_b = [e["label"] for e in resp_b.json()]
    assert "Token B" in labels_b
    assert "Token A" not in labels_b


@pytest.mark.asyncio
async def test_agent_register_with_durable_credentials(client):
    async with TestSession() as db:
        await _create_user(db, "flora_reg@test.zm", UserRole.SUPER_ADMIN)
    token = await _login(client, "flora_reg@test.zm")

    resp = await client.post(
        "/api/v1/flora/agents/register",
        json={
            "name": "Durable Agent",
            "agent_type": "transaction_watcher",
            "version": "2.0.0",
            "capabilities": ["scoring", "heartbeat"],
            "config": {"mode": "enforce"},
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["agent_secret"] is not None
    assert data["agent_auth_token"] is not None
    assert data["agent_key"].startswith("flora_")

    # Agent should appear in list with has_auth_token=true
    list_resp = await client.get("/api/v1/flora/agents", headers={"Authorization": f"Bearer {token}"})
    agents = [a for a in list_resp.json() if a["id"] == data["id"]]
    assert len(agents) == 1
    assert agents[0]["has_auth_token"] is True
