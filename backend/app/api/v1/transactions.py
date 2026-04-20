import time
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from typing import List, Optional
from app.database import get_db
from app.models.transaction import Transaction, TransactionStatus, RiskLevel
from app.models.user import User
from app.schemas.transaction import TransactionCreate, TransactionRead, TransactionScore, BatchScoreRequest, BatchScoreResponse
from app.services.fraud_scoring import score_transaction
from app.services.alert_service import create_fraud_alert
from app.services.entity_resolution import resolve_transaction_entities
from app.services.community_intelligence import check_community_reports
from app.core.auth import get_current_user
from app.core.websocket import ws_manager
from app.config import settings
import structlog

router = APIRouter(prefix="/transactions", tags=["Transactions"])
logger = structlog.get_logger()


@router.post("/score", response_model=TransactionScore, status_code=status.HTTP_200_OK)
async def score_single_transaction(
    payload: TransactionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tx_data = payload.model_dump()

    # Check sender/receiver against verified community scam reports before ML scoring.
    community_flags = await check_community_reports(
        db,
        sender_account=tx_data.get("sender_account", ""),
        receiver_account=tx_data.get("receiver_account", ""),
    )
    tx_data["_community_flags"] = community_flags

    scoring = await score_transaction(tx_data)

    transaction = Transaction(
        **{k: v for k, v in tx_data.items() if hasattr(Transaction, k)},
        fraud_score=scoring["fraud_score"],
        anomaly_score=scoring["anomaly_score"],
        velocity_score=scoring["velocity_score"],
        risk_level=scoring["risk_level"],
        fraud_reasons=scoring["fraud_reasons"],
        model_version=scoring["model_version"],
        processing_time_ms=scoring["processing_time_ms"],
        status=TransactionStatus.FLAGGED if scoring["risk_level"] in (RiskLevel.HIGH, RiskLevel.CRITICAL) else TransactionStatus.APPROVED,
    )
    db.add(transaction)
    await db.flush()

    await resolve_transaction_entities(db, transaction)

    alert = None
    if scoring["risk_level"] in (RiskLevel.HIGH, RiskLevel.CRITICAL):
        alert = await create_fraud_alert(db, transaction, scoring)

    await db.commit()

    await ws_manager.broadcast({
        "event": "transaction_scored",
        "data": {
            "id": transaction.id,
            "amount": transaction.amount,
            "currency": transaction.currency,
            "fraud_score": scoring["fraud_score"],
            "risk_level": scoring["risk_level"].value,
            "sender_account": transaction.sender_account[:6] + "***",
            "alert_id": alert.id if alert else None,
        }
    })

    return TransactionScore(
        transaction_id=transaction.id,
        fraud_score=scoring["fraud_score"],
        anomaly_score=scoring["anomaly_score"],
        velocity_score=scoring["velocity_score"],
        risk_level=scoring["risk_level"],
        fraud_reasons=scoring["fraud_reasons"],
        processing_time_ms=scoring["processing_time_ms"],
        recommended_action=scoring["recommended_action"],
    )


@router.post("/batch", response_model=BatchScoreResponse)
async def batch_score(
    payload: BatchScoreRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    start = time.time()
    results = []
    high_risk_count = 0

    for tx_create in payload.transactions:
        tx_data = tx_create.model_dump()
        community_flags = await check_community_reports(
            db,
            sender_account=tx_data.get("sender_account", ""),
            receiver_account=tx_data.get("receiver_account", ""),
        )
        tx_data["_community_flags"] = community_flags
        scoring = await score_transaction(tx_data)

        transaction = Transaction(
            **{k: v for k, v in tx_data.items() if hasattr(Transaction, k)},
            fraud_score=scoring["fraud_score"],
            anomaly_score=scoring["anomaly_score"],
            velocity_score=scoring["velocity_score"],
            risk_level=scoring["risk_level"],
            fraud_reasons=scoring["fraud_reasons"],
            model_version=scoring["model_version"],
            processing_time_ms=scoring["processing_time_ms"],
            status=TransactionStatus.FLAGGED if scoring["risk_level"] in (RiskLevel.HIGH, RiskLevel.CRITICAL) else TransactionStatus.APPROVED,
        )
        db.add(transaction)
        await db.flush()

        if scoring["risk_level"] in (RiskLevel.HIGH, RiskLevel.CRITICAL):
            high_risk_count += 1
            await create_fraud_alert(db, transaction, scoring)

        results.append(TransactionScore(
            transaction_id=transaction.id,
            fraud_score=scoring["fraud_score"],
            anomaly_score=scoring["anomaly_score"],
            velocity_score=scoring["velocity_score"],
            risk_level=scoring["risk_level"],
            fraud_reasons=scoring["fraud_reasons"],
            processing_time_ms=scoring["processing_time_ms"],
            recommended_action=scoring["recommended_action"],
        ))

    await db.commit()
    total_ms = int((time.time() - start) * 1000)

    return BatchScoreResponse(
        results=results,
        total=len(results),
        high_risk_count=high_risk_count,
        processing_time_ms=total_ms,
    )


@router.get("", response_model=List[TransactionRead])
async def list_transactions(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, le=500),
    risk_level: Optional[RiskLevel] = None,
    status: Optional[TransactionStatus] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = select(Transaction).order_by(desc(Transaction.created_at)).offset(skip).limit(limit)
    if risk_level:
        q = q.where(Transaction.risk_level == risk_level)
    if status:
        q = q.where(Transaction.status == status)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/{transaction_id}", response_model=TransactionRead)
async def get_transaction(
    transaction_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Transaction).where(Transaction.id == transaction_id))
    tx = result.scalar_one_or_none()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return tx
