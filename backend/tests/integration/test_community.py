import uuid
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db
from app.models.community import ScamReport, ReportCategory, ReportStatus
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


@pytest_asyncio.fixture
async def admin_token():
    async with TestSession() as db:
        user = User(
            id=str(uuid.uuid4()),
            email="community_admin@fraudsense.zm",
            hashed_password=hash_password("Admin@1234"),
            full_name="Community Admin",
            role=UserRole.SUPER_ADMIN,
        )
        db.add(user)
        await db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        login = await c.post("/api/v1/auth/login", json={
            "email": "community_admin@fraudsense.zm",
            "password": "Admin@1234",
        })
        return login.json()["access_token"]


@pytest.mark.asyncio
async def test_public_lookup_only_returns_verified_reports(client):
    async with TestSession() as db:
        db.add_all([
            ScamReport(
                id=str(uuid.uuid4()),
                phone_number="+260971234567",
                category=ReportCategory.PHISHING,
                description="Verified phishing attempt",
                status=ReportStatus.VERIFIED,
            ),
            ScamReport(
                id=str(uuid.uuid4()),
                phone_number="+260971234567",
                category=ReportCategory.LOAN_FRAUD,
                description="Pending report should remain private",
                status=ReportStatus.PENDING,
            ),
        ])
        await db.commit()

    response = await client.get("/api/v1/community/lookup/%2B260971234567")
    assert response.status_code == 200
    data = response.json()
    assert data["report_count"] == 1
    assert data["verified_count"] == 1
    assert data["reports"][0]["description"] == "Verified phishing attempt"


@pytest.mark.asyncio
async def test_moderation_review_can_publish_report(client, admin_token):
    report_id = str(uuid.uuid4())
    async with TestSession() as db:
        db.add(ScamReport(
            id=report_id,
            phone_number="+260960112233",
            category=ReportCategory.MOBILE_MONEY_FRAUD,
            description="Awaiting review",
            status=ReportStatus.PENDING,
        ))
        await db.commit()

    review_response = await client.patch(
        f"/api/v1/community/moderation/reports/{report_id}",
        json={"status": "verified", "review_notes": "Cross-checked with evidence."},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert review_response.status_code == 200
    assert review_response.json()["status"] == "verified"

    public_lookup = await client.get("/api/v1/community/lookup/%2B260960112233")
    assert public_lookup.status_code == 200
    assert public_lookup.json()["report_count"] == 1
    assert public_lookup.json()["reports"][0]["review_notes"] == "Cross-checked with evidence."
