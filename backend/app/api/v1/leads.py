import os
import re
import uuid

import aiofiles
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from typing import List, Dict, Any
from datetime import datetime

from app.config import settings
from app.core.rate_limit import limiter
from app.database import get_db
from app.models.audit import AuditLog
from app.models.user import User
from app.models.lead_intelligence import LeadInvestigation, LeadFinding, InputType, FindingStatus, JobStatus
from app.core.auth import get_current_user, require_analyst
from app.services import deep_search_service
from app.services.lead_intelligence_service import lead_intelligence_service

router = APIRouter(prefix="/leads", tags=["Leads"])

DEEP_SEARCH_UPLOAD_DIR = os.path.join(settings.UPLOADS_DIR, "deep_search")
BORROWER_VERIFICATION_UPLOAD_DIR = os.path.join(settings.UPLOADS_DIR, "borrower_verification")
ALLOWED_PHOTO_MIME = {"image/jpeg", "image/png", "image/webp"}
MAX_PHOTO_BYTES = 10 * 1024 * 1024  # 10 MB


async def _save_photo_upload(photo: UploadFile, upload_dir: str) -> str:
    if photo.content_type not in ALLOWED_PHOTO_MIME:
        raise HTTPException(status_code=400, detail="Only JPEG, PNG, or WebP images are allowed.")
    content = await photo.read()
    if len(content) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=400, detail="Photo too large (max 10 MB).")
    os.makedirs(upload_dir, exist_ok=True)
    ext = photo.filename.rsplit(".", 1)[-1].lower() if photo.filename and "." in photo.filename else "jpg"
    filename = f"{uuid.uuid4()}.{ext}"
    photo_path = os.path.join(upload_dir, filename)
    async with aiofiles.open(photo_path, "wb") as f:
        await f.write(content)
    return photo_path

DEEP_SEARCH_KNOWN_LIMITATIONS = [
    "SpiderFoot results are automated OSINT correlations, not verified facts -- treat every result as a lead "
    "to manually confirm, not a conclusion. False positives and stale/outdated data are expected.",
    "Photo matching only checks against photos previously uploaded to FraudSense itself -- it does NOT search "
    "the wider internet (no FOSS or free tool can do that at web scale). \"No match\" only means \"not reused "
    "on this platform before,\" not \"unused elsewhere online.\"",
    "No facial recognition or identity matching is performed on the photo -- only whether the same image file "
    "was seen in a prior submission.",
    "Name-to-phone linkage is inferred from public OSINT correlation, not confirmed against any telco or KYC "
    "registry -- it does not prove the named person owns or controls this phone number.",
    "This is a decision-support lookup, not a guarantee -- keep a human reviewer in the loop before taking "
    "action based on these results.",
]


@router.post("/investigate", response_model=Dict[str, Any])
async def investigate_lead(
    input_type: str = Query(..., description="domain, company, phone, email, person"),
    input_value: str = Query(..., min_length=2, max_length=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    valid_types = {"domain", "company", "phone", "email", "person"}
    if input_type not in valid_types:
        raise HTTPException(status_code=400, detail=f"Invalid input_type. Must be one of: {', '.join(valid_types)}")

    investigation = await lead_intelligence_service.investigate(input_type, input_value, db, current_user.id)
    return await _build_response(investigation, db)


@router.post("/borrower-verification", response_model=Dict[str, Any])
async def verify_borrower_for_lender(
    full_name: str = Form(""),
    phone: str = Form(""),
    national_id: str = Form(""),
    email: str = Form(""),
    employer: str = Form(""),
    website: str = Form(""),
    requested_amount: str = Form(""),
    monthly_income: str = Form(""),
    phone_id_token: str = Form(""),
    photo: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    payload = {
        "full_name": full_name, "phone": phone, "national_id": national_id, "email": email,
        "employer": employer, "website": website, "requested_amount": requested_amount,
        "monthly_income": monthly_income, "phone_id_token": phone_id_token,
    }
    if not any(str(payload.get(k) or "").strip() for k in ("full_name", "phone", "email", "national_id")):
        raise HTTPException(
            status_code=400,
            detail="Provide at least one borrower identity field: full_name, phone, email, or national_id.",
        )
    photo_path = await _save_photo_upload(photo, BORROWER_VERIFICATION_UPLOAD_DIR) if photo is not None else None
    return await lead_intelligence_service.verify_borrower(payload, db, current_user.id, photo_path=photo_path)


@router.post("/deep-search", status_code=202, response_model=Dict[str, Any])
@limiter.limit(settings.DEEP_SEARCH_RATE_LIMIT)
async def submit_deep_search(
    request: Request,
    background_tasks: BackgroundTasks,
    full_name: str = Form(..., min_length=2, max_length=200),
    phone: str = Form(..., min_length=6, max_length=30),
    photo: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Submit a name + phone (+ optional photo) deep search.

    Runs as a background job (SpiderFoot OSINT aggregation + self-hosted
    photo-reuse check) since it can take up to a few minutes -- returns
    immediately with an investigation id to poll via GET /deep-search/{id}.
    """
    phone_digits = re.sub(r"\D", "", phone)
    if len(phone_digits) < 6:
        raise HTTPException(status_code=400, detail="Provide a valid phone number.")

    photo_path = await _save_photo_upload(photo, DEEP_SEARCH_UPLOAD_DIR) if photo is not None else None

    investigation = LeadInvestigation(
        input_type=InputType.DEEP_SEARCH,
        input_value=full_name.strip(),
        normalized_value=full_name.strip().lower(),
        subject_name=full_name.strip(),
        subject_phone=phone_digits,
        photo_path=photo_path,
        status=JobStatus.PENDING,
        created_by=current_user.id,
    )
    db.add(investigation)
    await db.flush()

    db.add(AuditLog(
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
        action="leads.deep_search.submit",
        resource_type="lead_investigation",
        resource_id=investigation.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        request_data={"full_name": full_name, "phone": phone, "photo_uploaded": photo is not None},
        response_status=202,
    ))
    await db.commit()

    background_tasks.add_task(deep_search_service.run_job, investigation.id)

    return {
        "investigation_id": investigation.id,
        "status": investigation.status,
        "poll_url": f"/leads/deep-search/{investigation.id}",
    }


@router.get("/deep-search/{investigation_id}", response_model=Dict[str, Any])
async def get_deep_search_status(
    investigation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(LeadInvestigation).where(LeadInvestigation.id == investigation_id))
    investigation = result.scalar_one_or_none()
    if not investigation:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return await _build_response(investigation, db)


@router.get("/investigations", response_model=List[Dict[str, Any]])
async def list_investigations(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    input_type: str | None = Query(None),
    risk_level: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = select(LeadInvestigation)
    if input_type:
        q = q.where(LeadInvestigation.input_type == input_type)
    if risk_level:
        q = q.where(LeadInvestigation.risk_level == risk_level)
    q = q.order_by(desc(LeadInvestigation.created_at)).offset(skip).limit(limit)
    result = await db.execute(q)
    investigations = result.scalars().all()

    output = []
    for inv in investigations:
        findings_result = await db.execute(
            select(LeadFinding).where(LeadFinding.investigation_id == inv.id)
        )
        findings = findings_result.scalars().all()
        output.append(await _serialize_investigation(inv, list(findings)))
    return output


@router.get("/investigations/{investigation_id}", response_model=Dict[str, Any])
async def get_investigation(
    investigation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(LeadInvestigation).where(LeadInvestigation.id == investigation_id))
    investigation = result.scalar_one_or_none()
    if not investigation:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return await _build_response(investigation, db)


async def _build_response(investigation: LeadInvestigation, db: AsyncSession) -> Dict[str, Any]:
    result = await db.execute(
        select(LeadFinding).where(LeadFinding.investigation_id == investigation.id)
    )
    findings = result.scalars().all()
    return await _serialize_investigation(investigation, list(findings))


async def _serialize_investigation(inv: LeadInvestigation, findings: List[LeadFinding]) -> Dict[str, Any]:
    timeline = _build_timeline(findings)
    grouped = _group_findings(findings)
    input_type = inv.input_type.value if hasattr(inv.input_type, 'value') else inv.input_type

    return {
        "id": inv.id,
        "input_type": input_type,
        "input_value": inv.input_value,
        "normalized_value": inv.normalized_value,
        "overall_score": inv.overall_score,
        "risk_level": inv.risk_level.value if hasattr(inv.risk_level, 'value') else inv.risk_level,
        "verdict": inv.verdict,
        "summary": inv.summary,
        "finding_count": inv.finding_count,
        "critical_count": inv.critical_count,
        "warning_count": inv.warning_count,
        "info_count": inv.info_count,
        "clean_count": inv.clean_count,
        "completed": inv.completed,
        "created_by": inv.created_by,
        "created_at": inv.created_at.isoformat() if inv.created_at else None,
        "completed_at": inv.completed_at.isoformat() if inv.completed_at else None,
        "status": inv.status.value if hasattr(inv.status, 'value') else inv.status,
        "error_message": inv.error_message,
        "subject_name": inv.subject_name,
        "known_limitations": DEEP_SEARCH_KNOWN_LIMITATIONS if input_type == InputType.DEEP_SEARCH.value else [],
        "findings": [_serialize_finding(f) for f in findings],
        "timeline": timeline,
        "grouped_findings": grouped,
    }


def _serialize_finding(f: LeadFinding) -> Dict[str, Any]:
    return {
        "id": f.id,
        "check_type": f.check_type,
        "status": f.status.value if hasattr(f.status, 'value') else f.status,
        "title": f.title,
        "description": f.description,
        "score_impact": f.score_impact,
        "source": f.source,
        "source_url": f.source_url,
        "details": f.details or {},
        "occurred_at": f.occurred_at.isoformat() if f.occurred_at else None,
        "created_at": f.created_at.isoformat() if f.created_at else None,
    }


def _build_timeline(findings: List[LeadFinding]) -> List[Dict[str, Any]]:
    events = []
    for f in findings:
        if f.occurred_at:
            events.append({
                "event_date": f.occurred_at.isoformat(),
                "title": f.title,
                "description": f.description,
                "check_type": f.check_type,
                "status": f.status.value if hasattr(f.status, 'value') else f.status,
                "source": f.source,
            })
    events.sort(key=lambda e: e["event_date"])
    return events


def _group_findings(findings: List[LeadFinding]) -> Dict[str, List[Dict[str, Any]]]:
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for f in findings:
        key = f.check_type
        if key not in grouped:
            grouped[key] = []
        grouped[key].append(_serialize_finding(f))
    return grouped
