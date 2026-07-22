from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from typing import List, Dict, Any
from datetime import datetime

from app.database import get_db
from app.models.user import User
from app.models.lead_intelligence import LeadInvestigation, LeadFinding, InputType, FindingStatus
from app.core.auth import get_current_user, require_analyst
from app.services.lead_intelligence_service import lead_intelligence_service

router = APIRouter(prefix="/leads", tags=["Leads"])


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

    return {
        "id": inv.id,
        "input_type": inv.input_type.value if hasattr(inv.input_type, 'value') else inv.input_type,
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
