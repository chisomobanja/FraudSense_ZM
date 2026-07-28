import uuid

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db
from app.models.user import User, UserRole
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
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest_asyncio.fixture
async def admin_token():
    async with TestSession() as db:
        user = User(
            id=str(uuid.uuid4()),
            email="flora_admin@fraudsense.zm",
            hashed_password=hash_password("Admin@1234"),
            full_name="Flora Admin",
            role=UserRole.SUPER_ADMIN,
        )
        db.add(user)
        await db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        login = await c.post("/api/v1/auth/login", json={
            "email": "flora_admin@fraudsense.zm",
            "password": "Admin@1234",
        })
        return login.json()["access_token"]


@pytest.mark.asyncio
async def test_flora_status_endpoint(client, admin_token):
    response = await client.get(
        "/api/v1/flora/status",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "deployments" in data
    assert "agents" in data
    assert "policies" in data
    assert "counters" in data


@pytest.mark.asyncio
async def test_flora_policy_creation(client, admin_token):
    response = await client.post(
        "/api/v1/flora/policies",
        json={
            "name": "Test Flora Policy",
            "description": "Integration test policy",
            "scope": {"deployment": "normal"},
            "initial_rules": {"risk": {"high": 0.7, "critical": 0.9}},
            "thresholds": {"fraud_score_high": 0.7, "fraud_score_critical": 0.9},
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Flora Policy"
    assert len(data["versions"]) == 1
    assert data["versions"][0]["version_tag"] == "v1"


@pytest.mark.asyncio
async def test_flora_agent_registration_and_heartbeat(client, admin_token):
    register_response = await client.post(
        "/api/v1/flora/agents/register",
        json={
            "name": "Integration Watcher",
            "agent_type": "transaction_watcher",
            "version": "1.0.0",
            "capabilities": ["transaction_scoring"],
            "config": {"mode": "watch"},
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert register_response.status_code == 201
    registered = register_response.json()
    assert registered["status"] == "offline"
    assert registered["agent_key"].startswith("flora_")

    heartbeat_response = await client.post(
        f"/api/v1/flora/agents/{registered['id']}/heartbeat",
        json={
            "status": "online",
            "health_score": 0.95,
            "details": {"source": "integration-test"},
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert heartbeat_response.status_code == 200
    heartbeat = heartbeat_response.json()
    assert heartbeat["status"] == "online"
    assert heartbeat["health_score"] == 0.95
