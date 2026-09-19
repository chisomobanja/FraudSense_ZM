import os
import uuid
import hashlib
import secrets
import aiofiles
from datetime import datetime, date
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Header
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from typing import Optional, List
from app.database import get_db
from app.models.community import ScamReport, ReportStatus, BusinessApiKey, ApiKeyTier
from app.models.user import User
from app.schemas.community import (
    ScamReportCreate, ScamReportRead, ScamReportModerationRead, ScamReportReviewUpdate,
    PhoneLookupResult, ApiKeyCreate, ApiKeyRead, ApiKeyCreateResponse, ApiKeyUpdate,
)
from app.core.auth import require_admin, require_analyst
from app.config import settings
from app.ml.normalization import canonical_account
from app.services.community_intelligence import _canonical_forms
from app.services.entity_resolution import flag_account, clear_account_flag

router = APIRouter(prefix="/community", tags=["Community DB"])

TIER_LIMITS = {
    ApiKeyTier.FREE: 100,
    ApiKeyTier.STARTER: 10_000,
    ApiKeyTier.BUSINESS: 100_000,
    ApiKeyTier.ENTERPRISE: 10_000_000,
}

UPLOAD_DIR = settings.UPLOADS_DIR
ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp", "application/pdf"}
MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB


def _hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _normalize_phone(phone: str) -> str:
    # Store Zambian numbers in one canonical form (0XXXXXXXXX) so that reports,
    # lookups and transaction screening all agree regardless of how it was typed.
    return canonical_account(phone.strip().replace(" ", "").replace("-", "").replace("(", "").replace(")", ""))


def _compute_confidence(reports: list) -> tuple[float, str]:
    if not reports:
        return 0.0, "clean"
    verified = [r for r in reports if r.status == ReportStatus.VERIFIED]
    upvote_sum = sum(r.upvotes for r in reports)
    score = min(1.0, len(verified) * 0.6 + len(reports) * 0.08 + upvote_sum * 0.02)
    score = round(score, 3)
    if score >= 0.6:
        risk = "high"
    elif score >= 0.3:
        risk = "medium"
    else:
        risk = "low"
    return score, risk


async def _resolve_api_key(
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
) -> Optional[BusinessApiKey]:
    if not x_api_key:
        return None
    key_hash = _hash_key(x_api_key)
    result = await db.execute(
        select(BusinessApiKey).where(BusinessApiKey.key_hash == key_hash)
    )
    key = result.scalar_one_or_none()
    if not key or not key.is_active:
        raise HTTPException(status_code=401, detail="Invalid or inactive API key")

    today = date.today()
    if key.usage_reset_at is None or key.usage_reset_at.date() < today:
        key.usage_today = 0
        key.usage_reset_at = datetime.utcnow()

    if key.usage_today >= key.daily_limit:
        raise HTTPException(status_code=429, detail="Daily rate limit exceeded. Request a higher research quota at fraudsenselabs.com/community/api.")

    key.usage_today += 1
    key.total_lookups += 1
    key.last_used_at = datetime.utcnow()
    await db.commit()
    await db.refresh(key)
    return key


# ── Public endpoints ─────────────────────────────────────────────────────────

@router.get("/stats")
async def community_stats(db: AsyncSession = Depends(get_db)):
    total = (await db.execute(select(func.count(ScamReport.id)))).scalar()
    verified = (await db.execute(
        select(func.count(ScamReport.id)).where(ScamReport.status == ReportStatus.VERIFIED)
    )).scalar()
    pending = (await db.execute(
        select(func.count(ScamReport.id)).where(ScamReport.status == ReportStatus.PENDING)
    )).scalar()
    unique_numbers = (await db.execute(
        select(func.count(func.distinct(ScamReport.phone_number)))
    )).scalar()
    unique_verified = (await db.execute(
        select(func.count(func.distinct(ScamReport.phone_number))).where(ScamReport.status == ReportStatus.VERIFIED)
    )).scalar()
    return {
        "total_reports": total,
        "verified_reports": verified,
        "pending_reports": pending,
        "unique_numbers_reported": unique_numbers,
        "unique_numbers_verified": unique_verified,
    }


@router.get("/reports", response_model=List[ScamReportRead])
async def list_reports(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, le=100),
    category: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    q = (
        select(ScamReport)
        .where(ScamReport.status == ReportStatus.VERIFIED)
        .order_by(desc(ScamReport.created_at))
        .offset(skip)
        .limit(limit)
    )
    if category:
        q = q.where(ScamReport.category == category)
    result = await db.execute(q)
    return result.scalars().all()


@router.post("/reports", response_model=ScamReportRead, status_code=201)
async def submit_report(
    payload: ScamReportCreate,
    db: AsyncSession = Depends(get_db),
):
    phone = _normalize_phone(payload.phone_number)
    if len(phone) < 7:
        raise HTTPException(status_code=400, detail="Invalid phone number")

    report = ScamReport(
        phone_number=phone,
        category=payload.category,
        description=payload.description,
        message_text=payload.message_text or None,
        reporter_email=payload.reporter_email,
        evidence_description=payload.evidence_description,
        evidence_urls=[],
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return report


@router.post("/reports/{report_id}/upload", response_model=ScamReportRead)
async def upload_evidence(
    report_id: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(ScamReport).where(ScamReport.id == report_id))
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    if len(report.evidence_urls or []) >= 5:
        raise HTTPException(status_code=400, detail="Maximum 5 files per report")

    if file.content_type not in ALLOWED_MIME:
        raise HTTPException(status_code=400, detail="Only JPEG, PNG, WebP images and PDFs are allowed")

    content = await file.read()
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(status_code=400, detail="File too large (max 10 MB)")

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    ext = file.filename.rsplit(".", 1)[-1].lower() if file.filename and "." in file.filename else "bin"
    filename = f"{uuid.uuid4()}.{ext}"
    filepath = os.path.join(UPLOAD_DIR, filename)

    async with aiofiles.open(filepath, "wb") as f:
        await f.write(content)

    urls = list(report.evidence_urls or [])
    urls.append(f"/uploads/{filename}")
    report.evidence_urls = urls
    await db.commit()
    await db.refresh(report)
    return report


@router.post("/reports/{report_id}/upvote")
async def upvote_report(
    report_id: str,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(ScamReport).where(ScamReport.id == report_id))
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    report.upvotes += 1
    await db.commit()
    return {"upvotes": report.upvotes}


@router.get("/lookup/{phone_number}", response_model=PhoneLookupResult)
async def lookup_phone(
    phone_number: str,
    db: AsyncSession = Depends(get_db),
    api_key: Optional[BusinessApiKey] = Depends(_resolve_api_key),
):
    phone = _normalize_phone(phone_number)
    result = await db.execute(
        select(ScamReport)
        .where(ScamReport.phone_number.in_(_canonical_forms(phone)))
        .where(ScamReport.status == ReportStatus.VERIFIED)
        .order_by(desc(ScamReport.created_at))
    )
    reports = result.scalars().all()
    verified = [r for r in reports if r.status == ReportStatus.VERIFIED]
    confidence, risk = _compute_confidence(reports)
    categories = list({r.category.value for r in reports})

    return PhoneLookupResult(
        phone_number=phone,
        report_count=len(reports),
        verified_count=len(verified),
        confidence_score=confidence,
        risk_level=risk if reports else "clean",
        categories=categories,
        reports=[ScamReportRead.model_validate(r) for r in reports],
    )


@router.get("/moderation/stats")
async def moderation_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst()),
):
    total_reports = (await db.execute(select(func.count(ScamReport.id)))).scalar()
    pending_reports = (await db.execute(
        select(func.count(ScamReport.id)).where(ScamReport.status == ReportStatus.PENDING)
    )).scalar()
    verified_reports = (await db.execute(
        select(func.count(ScamReport.id)).where(ScamReport.status == ReportStatus.VERIFIED)
    )).scalar()
    rejected_reports = (await db.execute(
        select(func.count(ScamReport.id)).where(ScamReport.status == ReportStatus.REJECTED)
    )).scalar()
    active_keys = (await db.execute(
        select(func.count(BusinessApiKey.id)).where(BusinessApiKey.is_active == True)
    )).scalar()
    total_lookups = (await db.execute(select(func.sum(BusinessApiKey.total_lookups)))).scalar() or 0
    return {
        "total_reports": total_reports,
        "pending_reports": pending_reports,
        "verified_reports": verified_reports,
        "rejected_reports": rejected_reports,
        "active_keys": active_keys,
        "total_lookups": total_lookups,
    }


@router.get("/moderation/reports", response_model=List[ScamReportModerationRead])
async def list_reports_for_moderation(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, le=100),
    status: Optional[ReportStatus] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst()),
):
    q = select(ScamReport).order_by(
        ScamReport.status.asc(),
        desc(ScamReport.created_at),
    ).offset(skip).limit(limit)
    if status:
        q = q.where(ScamReport.status == status)
    result = await db.execute(q)
    return result.scalars().all()


@router.patch("/moderation/reports/{report_id}", response_model=ScamReportModerationRead)
async def review_report(
    report_id: str,
    payload: ScamReportReviewUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst()),
):
    result = await db.execute(select(ScamReport).where(ScamReport.id == report_id))
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    report.status = payload.status
    report.review_notes = payload.review_notes
    report.reviewed_by_user_id = current_user.id
    report.reviewed_at = datetime.utcnow()

    # Keep the entity graph in step with the moderation decision so detectors that
    # read Entity.is_flagged (merchant collusion, case analysis, flagged-account
    # screening) see verified scam numbers.
    if payload.status == ReportStatus.VERIFIED:
        await flag_account(db, report.phone_number, "verified_community_report")
    else:
        other_verified = await db.execute(
            select(func.count(ScamReport.id)).where(
                ScamReport.id != report.id,
                ScamReport.status == ReportStatus.VERIFIED,
                ScamReport.phone_number.in_(_canonical_forms(report.phone_number)),
            )
        )
        if not other_verified.scalar():
            await clear_account_flag(db, report.phone_number, "verified_community_report")
    await db.commit()
    await db.refresh(report)
    return report


# ── API key management ────────────────────────────────────────────────────────

@router.post("/keys", response_model=ApiKeyCreateResponse, status_code=201)
async def create_api_key(
    payload: ApiKeyCreate,
    db: AsyncSession = Depends(get_db),
):
    raw_key = f"fs_{secrets.token_urlsafe(32)}"
    key_hash = _hash_key(raw_key)
    prefix = raw_key[:12]

    tier = payload.tier if payload.tier in TIER_LIMITS else ApiKeyTier.FREE
    daily_limit = TIER_LIMITS[tier]

    key = BusinessApiKey(
        name=payload.name,
        email=payload.email,
        key_hash=key_hash,
        key_prefix=prefix,
        tier=tier,
        daily_limit=daily_limit,
    )
    db.add(key)
    await db.commit()
    await db.refresh(key)

    return ApiKeyCreateResponse(
        **ApiKeyRead.model_validate(key).model_dump(),
        raw_key=raw_key,
    )


@router.get("/keys/me", response_model=ApiKeyRead)
async def my_key_usage(
    x_api_key: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    if not x_api_key:
        raise HTTPException(status_code=401, detail="X-API-Key header required")
    key_hash = _hash_key(x_api_key)
    result = await db.execute(
        select(BusinessApiKey).where(BusinessApiKey.key_hash == key_hash)
    )
    key = result.scalar_one_or_none()
    if not key or not key.is_active:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return key


@router.get("/moderation/keys", response_model=List[ApiKeyRead])
async def list_api_keys(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst()),
):
    result = await db.execute(select(BusinessApiKey).order_by(desc(BusinessApiKey.created_at)))
    return result.scalars().all()


@router.patch("/moderation/keys/{key_id}", response_model=ApiKeyRead)
async def update_api_key(
    key_id: str,
    payload: ApiKeyUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin()),
):
    result = await db.execute(select(BusinessApiKey).where(BusinessApiKey.id == key_id))
    key = result.scalar_one_or_none()
    if not key:
        raise HTTPException(status_code=404, detail="API key not found")

    if payload.tier is not None:
        key.tier = payload.tier
        if payload.daily_limit is None:
            key.daily_limit = TIER_LIMITS[payload.tier]
    if payload.daily_limit is not None:
        key.daily_limit = payload.daily_limit
    if payload.is_active is not None:
        key.is_active = payload.is_active

    await db.commit()
    await db.refresh(key)
    return key
