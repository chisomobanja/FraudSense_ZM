from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, and_
from typing import List, Optional
from datetime import datetime
from app.database import get_db
from app.models.alert import Alert, AlertStatus, AlertType
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.alert import AlertRead, AlertResolve
from app.core.auth import get_current_user, require_analyst, scope_query_to_tenant, ensure_record_tenant_access

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("", response_model=List[AlertRead])
async def list_alerts(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, le=500),
    status_filter: Optional[AlertStatus] = Query(None, alias="status"),
    alert_type: Optional[AlertType] = None,
    min_score: Optional[float] = Query(None, ge=0, le=1),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = select(Alert)
    q = scope_query_to_tenant(q, Alert, current_user)
    if status_filter:
        q = q.where(Alert.status == status_filter)
    if alert_type:
        q = q.where(Alert.alert_type == alert_type)
    if min_score is not None:
        q = q.where(Alert.fraud_score >= min_score)
    q = q.order_by(Alert.priority, desc(Alert.created_at)).offset(skip).limit(limit)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/{alert_id}", response_model=AlertRead)
async def get_alert(
    alert_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        scope_query_to_tenant(select(Alert), Alert, current_user).where(Alert.id == alert_id)
    )
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert


@router.post("/{alert_id}/resolve", response_model=AlertRead)
async def resolve_alert(
    alert_id: str,
    payload: AlertResolve,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst()),
):
    result = await db.execute(
        scope_query_to_tenant(select(Alert), Alert, current_user).where(Alert.id == alert_id)
    )
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    alert.status = payload.status
    alert.resolution_note = payload.resolution_note
    alert.resolved_by = current_user.id
    alert.resolved_at = datetime.utcnow()

    if alert.transaction_id and payload.is_fraud_confirmed is not None:
        tx_result = await db.execute(select(Transaction).where(Transaction.id == alert.transaction_id))
        tx = tx_result.scalar_one_or_none()
        if tx:
            ensure_record_tenant_access(current_user, tx)
            tx.is_fraud_confirmed = payload.is_fraud_confirmed

    await db.commit()
    await db.refresh(alert)
    return alert


@router.get("/stats/summary", response_model=dict)
async def alert_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from sqlalchemy import func
    result = await db.execute(
        scope_query_to_tenant(select(Alert.status, func.count(Alert.id).label("count")), Alert, current_user)
        .group_by(Alert.status)
    )
    by_status = {row.status.value: row.count for row in result}

    type_result = await db.execute(
        scope_query_to_tenant(select(Alert.alert_type, func.count(Alert.id).label("count")), Alert, current_user)
        .group_by(Alert.alert_type)
        .order_by(desc("count"))
        .limit(5)
    )
    by_type = {row.alert_type.value: row.count for row in type_result}

    return {"by_status": by_status, "by_type": by_type, "total": sum(by_status.values())}
