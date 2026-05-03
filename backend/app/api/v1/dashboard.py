from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc, and_, case
from datetime import datetime, timedelta
from typing import Dict, Any, List
from app.database import get_db
from app.models.transaction import Transaction, RiskLevel
from app.models.alert import Alert, AlertStatus
from app.models.case import Case, CaseStatus
from app.models.user import User
from app.core.auth import get_current_user

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=Dict[str, Any])
async def overview(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    now = datetime.utcnow()
    day_ago = now - timedelta(hours=24)
    week_ago = now - timedelta(days=7)

    total_tx = await db.scalar(select(func.count(Transaction.id)))
    tx_24h = await db.scalar(select(func.count(Transaction.id)).where(Transaction.created_at >= day_ago))
    fraud_24h = await db.scalar(
        select(func.count(Transaction.id)).where(
            and_(Transaction.created_at >= day_ago, Transaction.risk_level.in_([RiskLevel.HIGH, RiskLevel.CRITICAL]))
        )
    )
    open_alerts = await db.scalar(select(func.count(Alert.id)).where(Alert.status == AlertStatus.OPEN))
    open_cases = await db.scalar(select(func.count(Case.id)).where(Case.status.in_([CaseStatus.OPEN, CaseStatus.INVESTIGATING])))

    volume_result = await db.execute(
        select(func.sum(Transaction.amount)).where(Transaction.created_at >= day_ago)
    )
    volume_24h = float(volume_result.scalar() or 0)

    avg_score_result = await db.execute(
        select(func.avg(Transaction.fraud_score)).where(Transaction.created_at >= day_ago)
    )
    avg_fraud_score = float(avg_score_result.scalar() or 0)

    return {
        "total_transactions": total_tx or 0,
        "transactions_24h": tx_24h or 0,
        "fraud_detected_24h": fraud_24h or 0,
        "fraud_rate_24h": round((fraud_24h or 0) / max(tx_24h or 1, 1) * 100, 2),
        "open_alerts": open_alerts or 0,
        "open_cases": open_cases or 0,
        "volume_24h_zmw": round(volume_24h, 2),
        "avg_fraud_score_24h": round(avg_fraud_score, 4),
    }


@router.get("/fraud-trend", response_model=List[Dict[str, Any]])
async def fraud_trend(
    days: int = Query(7, ge=1, le=30),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from sqlalchemy import cast, Date
    fraud_flag = case(
        (Transaction.risk_level.in_([RiskLevel.HIGH, RiskLevel.CRITICAL]), 1),
        else_=0,
    )

    result = await db.execute(
        select(
            cast(Transaction.created_at, Date).label("date"),
            func.count(Transaction.id).label("total"),
            func.sum(fraud_flag).label("fraud_count"),
            func.avg(Transaction.fraud_score).label("avg_score"),
        )
        .where(Transaction.created_at >= datetime.utcnow() - timedelta(days=days))
        .group_by(cast(Transaction.created_at, Date))
        .order_by(cast(Transaction.created_at, Date))
    )
    return [
        {
            "date": str(row.date),
            "total": row.total,
            "fraud_count": int(row.fraud_count or 0),
            "avg_score": round(float(row.avg_score or 0), 4),
            "fraud_rate": round(int(row.fraud_count or 0) / max(row.total, 1) * 100, 2),
        }
        for row in result
    ]


@router.get("/risk-distribution", response_model=Dict[str, Any])
async def risk_distribution(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Transaction.risk_level, func.count(Transaction.id).label("count"))
        .where(Transaction.risk_level.isnot(None))
        .group_by(Transaction.risk_level)
    )
    distribution = {row.risk_level.value: row.count for row in result}
    total = sum(distribution.values())
    return {
        "distribution": distribution,
        "total": total,
        "percentages": {k: round(v / max(total, 1) * 100, 2) for k, v in distribution.items()},
    }


@router.get("/top-merchants", response_model=List[Dict[str, Any]])
async def top_merchants(
    limit: int = Query(10, le=20),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(
            Transaction.merchant_category,
            func.count(Transaction.id).label("count"),
            func.avg(Transaction.fraud_score).label("avg_score"),
            func.sum(Transaction.amount).label("volume"),
        )
        .where(Transaction.merchant_category.isnot(None))
        .group_by(Transaction.merchant_category)
        .order_by(desc("count"))
        .limit(limit)
    )
    return [
        {
            "category": row.merchant_category,
            "transaction_count": row.count,
            "avg_fraud_score": round(float(row.avg_score or 0), 4),
            "total_volume": round(float(row.volume or 0), 2),
        }
        for row in result
    ]


@router.get("/recent-activity", response_model=List[Dict[str, Any]])
async def recent_activity(
    limit: int = Query(20, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Transaction)
        .order_by(desc(Transaction.created_at))
        .limit(limit)
    )
    txs = result.scalars().all()
    return [
        {
            "id": t.id,
            "amount": t.amount,
            "currency": t.currency,
            "sender": t.sender_account[:6] + "***" if t.sender_account else "N/A",
            "receiver": t.receiver_account[:6] + "***" if t.receiver_account else "N/A",
            "fraud_score": t.fraud_score,
            "risk_level": t.risk_level.value if t.risk_level else None,
            "status": t.status.value,
            "provider": t.provider,
            "created_at": t.created_at.isoformat(),
        }
        for t in txs
    ]
