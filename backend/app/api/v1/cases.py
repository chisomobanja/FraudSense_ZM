import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from typing import Dict, Any, List, Optional
from app.database import get_db
from app.models.case import Case, CaseStatus, CasePriority, CaseNote
from app.models.user import User
from app.schemas.case import CaseCreate, CaseRead, CaseUpdate, CaseNoteCreate, CaseNoteRead
from app.core.auth import (
    get_current_user,
    require_analyst,
    scope_query_to_tenant,
    resolve_tenant_id_for_write,
)

router = APIRouter(prefix="/cases", tags=["Cases"])


def _generate_case_number() -> str:
    import random
    return f"FS-{datetime.utcnow().year}-{random.randint(10000, 99999)}"


@router.post("", response_model=CaseRead, status_code=status.HTTP_201_CREATED)
async def create_case(
    payload: CaseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst()),
):
    case = Case(
        case_number=_generate_case_number(),
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        subject_account=payload.subject_account,
        suspect_accounts=payload.suspect_accounts,
        tags=payload.tags,
        tenant_id=resolve_tenant_id_for_write(current_user, payload.tenant_id),
    )
    db.add(case)
    await db.commit()
    await db.refresh(case)
    return case


@router.get("/stats/summary", response_model=dict)
async def case_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        scope_query_to_tenant(select(Case.status, func.count(Case.id)), Case, current_user).group_by(Case.status)
    )
    by_status = {row[0].value: row[1] for row in result}
    return {"by_status": by_status, "total": sum(by_status.values())}


@router.get("", response_model=List[CaseRead])
async def list_cases(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, le=200),
    status_filter: Optional[CaseStatus] = Query(None, alias="status"),
    priority: Optional[CasePriority] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from sqlalchemy.orm import selectinload
    q = (
        select(Case)
        .options(selectinload(Case.notes))
    )
    q = scope_query_to_tenant(q, Case, current_user)
    if status_filter:
        q = q.where(Case.status == status_filter)
    if priority:
        q = q.where(Case.priority == priority)
    q = q.order_by(Case.priority, desc(Case.created_at)).offset(skip).limit(limit)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/{case_id}", response_model=CaseRead)
async def get_case(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from sqlalchemy.orm import selectinload
    result = await db.execute(
        scope_query_to_tenant(select(Case).options(selectinload(Case.notes)), Case, current_user).where(Case.id == case_id)
    )
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


@router.patch("/{case_id}", response_model=CaseRead)
async def update_case(
    case_id: str,
    payload: CaseUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst()),
):
    from sqlalchemy.orm import selectinload
    result = await db.execute(
        scope_query_to_tenant(select(Case).options(selectinload(Case.notes)), Case, current_user).where(Case.id == case_id)
    )
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(case, field, val)

    if payload.status in (CaseStatus.CLOSED_FRAUD, CaseStatus.CLOSED_CLEARED):
        case.closed_at = datetime.utcnow()

    await db.commit()
    await db.refresh(case)
    return case


@router.post("/{case_id}/notes", response_model=CaseNoteRead)
async def add_note(
    case_id: str,
    payload: CaseNoteCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst()),
):
    result = await db.execute(scope_query_to_tenant(select(Case), Case, current_user).where(Case.id == case_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Case not found")

    note = CaseNote(
        case_id=case_id,
        author_id=current_user.id,
        author_name=current_user.full_name,
        content=payload.content,
        attachments=payload.attachments,
    )
    db.add(note)
    await db.commit()
    await db.refresh(note)
    return note


@router.post("/{case_id}/analyse", response_model=Dict[str, Any])
async def analyse_case(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst()),
):
    from app.services.case_analysis import analyse_case as run_analysis

    result = await db.execute(scope_query_to_tenant(select(Case), Case, current_user).where(Case.id == case_id))
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    return await run_analysis(db, case)
