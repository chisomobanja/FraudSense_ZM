import time
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from typing import List, Optional
from app.database import get_db
from app.models.transaction import Transaction, TransactionStatus, RiskLevel
from app.models.user import User
from app.schemas.transaction import TransactionCreate, TransactionRead, TransactionScore, BatchScoreRequest, BatchScoreResponse
from app.services.fraud_scoring import score_transaction
from app.services.alert_service import create_fraud_alert, escalate_alert_to_case
from app.services.scoring_engine import RiskPolicy
from app.ml.normalization import canonical_account
from app.services.entity_resolution import resolve_transaction_entities, check_flagged_accounts
from app.services.community_intelligence import check_community_reports
from app.ml.impossible_travel import detect_impossible_travel
from app.ml.cash_out_detector import detect_cash_out
from app.ml.merchant_collusion import detect_merchant_collusion
from app.ml.temporal_detector import detect_temporal_pattern
from app.ml.sim_swap_detector import detect_sim_swap
from app.ml.bulk_sim_fabrication import detect_bulk_sim_fabrication
from app.ml.ussd_exploitation import detect_ussd_exploitation
from app.ml.cross_border_abuse import detect_cross_border_abuse
from app.core.auth import get_current_user, scope_query_to_tenant, resolve_tenant_id_for_write
from app.core.websocket import ws_manager
from app.config import settings
import structlog
from app.flora.guard import evaluate_precheck
from app.flora.runtime import flora_runtime

router = APIRouter(prefix="/transactions", tags=["Transactions"])
logger = structlog.get_logger()


def _coerce_timestamp(raw_timestamp: object) -> datetime | None:
    if raw_timestamp is None:
        return None
    if isinstance(raw_timestamp, datetime):
        return raw_timestamp if raw_timestamp.tzinfo else raw_timestamp.replace(tzinfo=timezone.utc)
    try:
        return datetime.fromtimestamp(float(raw_timestamp), tz=timezone.utc)
    except (TypeError, ValueError, OSError):
        return None


async def _build_gap_flags(db: AsyncSession, tx_data: dict) -> dict:
    gap_flags = {}
    current_timestamp = _coerce_timestamp(tx_data.get("timestamp"))

    impossible_score, impossible_reasons = await detect_impossible_travel(
        db,
        tx_data.get("sender_account", ""),
        tx_data.get("latitude"),
        tx_data.get("longitude"),
        current_timestamp=current_timestamp,
    )
    if impossible_score > 0:
        gap_flags["impossible_travel"] = {
            "score": impossible_score, "reasons": impossible_reasons,
            "boost": settings.GAP_DETECTOR_IMPOSSIBLE_TRAVEL_BOOST,
            "floor": settings.GAP_DETECTOR_IMPOSSIBLE_TRAVEL_FLOOR,
        }

    cash_out_score, cash_out_reasons = await detect_cash_out(
        db,
        tx_data.get("sender_account", ""),
        tx_data.get("receiver_account", ""),
        tx_data.get("amount", 0),
        tx_data.get("merchant_category"),
        current_timestamp=current_timestamp,
    )
    if cash_out_score > 0:
        gap_flags["cash_out"] = {
            "score": cash_out_score, "reasons": cash_out_reasons,
            "boost": settings.GAP_DETECTOR_CASH_OUT_BOOST,
            "floor": settings.GAP_DETECTOR_CASH_OUT_FLOOR,
        }

    merchant_score, merchant_reasons = await detect_merchant_collusion(
        db,
        tx_data.get("sender_account", ""),
        tx_data.get("receiver_account", ""),
        tx_data.get("merchant_category"),
        tx_data.get("amount", 0),
    )
    if merchant_score > 0:
        gap_flags["merchant_collusion"] = {
            "score": merchant_score, "reasons": merchant_reasons,
            "boost": settings.GAP_DETECTOR_MERCHANT_COLLUSION_BOOST,
            "floor": settings.GAP_DETECTOR_MERCHANT_COLLUSION_FLOOR,
        }

    temporal_score, temporal_reasons = await detect_temporal_pattern(
        db,
        tx_data.get("sender_account", ""),
        tx_data.get("amount", 0),
        current_timestamp=current_timestamp,
    )
    if temporal_score > 0:
        gap_flags["temporal_pattern"] = {
            "score": temporal_score, "reasons": temporal_reasons,
            "boost": settings.GAP_DETECTOR_TEMPORAL_PATTERN_BOOST,
            "floor": settings.GAP_DETECTOR_TEMPORAL_PATTERN_FLOOR,
        }

    sim_swap_score, sim_swap_reasons = await detect_sim_swap(
        db,
        tx_data.get("sender_account", ""),
        tx_data.get("amount", 0),
        tx_data.get("device_fingerprint"),
        tx_data.get("ip_address"),
        tx_data.get("provider"),
        current_timestamp=current_timestamp,
    )
    if sim_swap_score > 0:
        gap_flags["sim_swap"] = {
            "score": sim_swap_score, "reasons": sim_swap_reasons,
            "boost": settings.GAP_DETECTOR_SIM_SWAP_BOOST,
            "floor": settings.GAP_DETECTOR_SIM_SWAP_FLOOR,
        }

    bulk_sim_score, bulk_sim_reasons = await detect_bulk_sim_fabrication(
        db,
        tx_data.get("sender_account", ""),
        tx_data.get("device_fingerprint"),
        tx_data.get("ip_address"),
        current_timestamp=current_timestamp,
    )
    if bulk_sim_score > 0:
        gap_flags["bulk_sim_fabrication"] = {
            "score": bulk_sim_score, "reasons": bulk_sim_reasons,
            "boost": settings.GAP_DETECTOR_BULK_SIM_BOOST,
            "floor": settings.GAP_DETECTOR_BULK_SIM_FLOOR,
        }

    ussd_score, ussd_reasons = await detect_ussd_exploitation(
        db,
        tx_data.get("sender_account", ""),
        tx_data.get("amount", 0),
        tx_data.get("payment_method"),
        tx_data.get("device_fingerprint"),
        current_timestamp=current_timestamp,
    )
    if ussd_score > 0:
        gap_flags["ussd_exploitation"] = {
            "score": ussd_score, "reasons": ussd_reasons,
            "boost": settings.GAP_DETECTOR_USSD_BOOST,
            "floor": settings.GAP_DETECTOR_USSD_FLOOR,
        }

    cross_border_score, cross_border_reasons = await detect_cross_border_abuse(
        db,
        tx_data.get("sender_account", ""),
        tx_data.get("receiver_account", ""),
        tx_data.get("amount", 0),
        tx_data.get("currency"),
        tx_data.get("location_country"),
        tx_data.get("location_city"),
        current_timestamp=current_timestamp,
    )
    if cross_border_score > 0:
        gap_flags["cross_border_abuse"] = {
            "score": cross_border_score, "reasons": cross_border_reasons,
            "boost": settings.GAP_DETECTOR_CROSS_BORDER_BOOST,
            "floor": settings.GAP_DETECTOR_CROSS_BORDER_FLOOR,
        }

    return gap_flags


_RISK_ORDER = {RiskLevel.LOW: 0, RiskLevel.MEDIUM: 1, RiskLevel.HIGH: 2, RiskLevel.CRITICAL: 3}
_FLORA_MIN_RISK = {"hold": RiskLevel.HIGH, "block": RiskLevel.CRITICAL}
_FLORA_STATUS = {
    "block": TransactionStatus.DECLINED,
    "hold": TransactionStatus.UNDER_REVIEW,
}
# Client-supplied timestamps further than this from server time are not trusted.
MAX_CLOCK_SKEW_SECONDS = 600


def _reference_time(raw_timestamp: object) -> datetime:
    """Time the transaction is evaluated at.

    History detectors look up Transaction.created_at (server insertion time), so a
    client-supplied timestamp of 0, or one days in the future, would put every
    lookback window outside the recorded history and silently disable them. Only a
    timestamp within a small clock-skew allowance is honoured.
    """
    server_now = datetime.now(timezone.utc)
    supplied = _coerce_timestamp(raw_timestamp)
    if supplied is None or abs((supplied - server_now).total_seconds()) > MAX_CLOCK_SKEW_SECONDS:
        return server_now
    return supplied


def _merge_intel_flags(*flag_sets: dict) -> dict:
    hits = [f for f in flag_sets if f and f.get("is_flagged")]
    if not hits:
        return {"is_flagged": False, "boost": 0.0, "reasons": []}
    merged = {
        "is_flagged": True,
        "boost": max(float(f.get("boost", 0.0)) for f in hits),
        "floor": max(float(f.get("floor", 0.0)) for f in hits),
        "reasons": list(dict.fromkeys(r for f in hits for r in f.get("reasons", []))),
    }
    categories = [c for f in hits for c in f.get("categories", [])]
    if categories:
        merged["categories"] = list(dict.fromkeys(categories))
    merged["report_count"] = sum(int(f.get("report_count", 0)) for f in hits)
    return merged


async def _screen_and_score(db: AsyncSession, current_user: User, payload: TransactionCreate):
    """Run the full detection pipeline for one transaction (no persistence)."""
    tx_data = payload.model_dump()
    tx_data["tenant_id"] = resolve_tenant_id_for_write(current_user, tx_data.get("tenant_id"))

    # One canonical key per account: velocity windows, graph nodes, history lookups and
    # entity resolution all key on it, so "+260971234567" and "0971234567" must not be
    # treated as different accounts.
    tx_data["sender_account"] = canonical_account(tx_data.get("sender_account"))
    tx_data["receiver_account"] = canonical_account(tx_data.get("receiver_account"))

    reference_time = _reference_time(tx_data.get("timestamp"))
    tx_data["timestamp"] = reference_time.timestamp()

    # Known-bad accounts: verified community reports and analyst-confirmed fraud.
    tx_data["_community_flags"] = _merge_intel_flags(
        await check_community_reports(
            db,
            sender_account=tx_data["sender_account"],
            receiver_account=tx_data["receiver_account"],
        ),
        await check_flagged_accounts(db, tx_data["sender_account"], tx_data["receiver_account"]),
    )
    tx_data["_gap_flags"] = await _build_gap_flags(db, tx_data)

    ab_tx_id = tx_data.get("external_id") or f"tx_{abs(hash(str(tx_data))) % 10**8}"
    try:
        scoring = await score_transaction(tx_data, transaction_id=ab_tx_id)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    scoring["gap_flags"] = tx_data.get("_gap_flags", {})

    flora_precheck = await evaluate_precheck(db, {
        "tenant_id": tx_data.get("tenant_id") or getattr(current_user, "tenant_id", None),
        "source": "transaction",
        "event_type": "transaction_precheck",
        "correlation_id": ab_tx_id,
        "timestamp": tx_data["timestamp"],
        "payload": {
            **tx_data,
            "transaction_id": ab_tx_id,
            "risk_level": scoring["risk_level"].value if hasattr(scoring["risk_level"], "value") else str(scoring["risk_level"]),
        },
        "risk_score": scoring["fraud_score"],
    })
    return tx_data, scoring, flora_precheck, ab_tx_id


def _apply_flora_decision(scoring: dict, flora_precheck) -> TransactionStatus:
    """Fold Flora's hold/block decision into the result returned to the caller.

    Flora watchers (velocity, community, graph) can hold or block a transaction the
    ML ensemble rates LOW. The persisted status used to reflect that while the API
    response still said "APPROVE - Low risk", and callers act on the response.
    """
    action = flora_precheck.decision.action_type.value
    floor = _FLORA_MIN_RISK.get(action)
    if floor is not None:
        if _RISK_ORDER[floor] > _RISK_ORDER[scoring["risk_level"]]:
            scoring["risk_level"] = floor
        scoring["fraud_score"] = round(max(scoring["fraud_score"], float(flora_precheck.combined_risk)), 4)
        reasons = [r for r in scoring["fraud_reasons"] if r != "No specific flags detected"]
        for watcher in flora_precheck.watchers:
            for reason in watcher.reasons:
                if reason not in reasons:
                    reasons.append(reason)
        if not reasons:
            reasons.append(flora_precheck.decision.reason)
        scoring["fraud_reasons"] = reasons
    scoring["recommended_action"] = RiskPolicy.from_settings().recommended_action(scoring["risk_level"])
    return _FLORA_STATUS.get(action, TransactionStatus.APPROVED)


async def _persist_scored_transaction(
    db: AsyncSession, tx_data: dict, scoring: dict, tx_status: TransactionStatus, flora_precheck
):
    transaction = Transaction(
        **{k: v for k, v in tx_data.items() if hasattr(Transaction, k)},
        fraud_score=scoring["fraud_score"],
        anomaly_score=scoring["anomaly_score"],
        velocity_score=scoring["velocity_score"],
        risk_level=scoring["risk_level"],
        fraud_reasons=scoring["fraud_reasons"],
        model_version=scoring["model_version"],
        processing_time_ms=scoring["processing_time_ms"],
        status=tx_status,
    )
    db.add(transaction)
    await db.flush()

    await resolve_transaction_entities(db, transaction)

    alert = None
    action = flora_precheck.decision.action_type.value
    if action in {"hold", "block"} or scoring["risk_level"] in (RiskLevel.HIGH, RiskLevel.CRITICAL):
        alert = await create_fraud_alert(db, transaction, scoring)
        if tx_status == TransactionStatus.DECLINED:
            await escalate_alert_to_case(db, transaction, alert, source="transaction_precheck")
    return transaction, alert


def _score_response(transaction: Transaction, scoring: dict, tx_status: TransactionStatus) -> TransactionScore:
    return TransactionScore(
        transaction_id=transaction.id,
        fraud_score=scoring["fraud_score"],
        anomaly_score=scoring["anomaly_score"],
        velocity_score=scoring["velocity_score"],
        risk_level=scoring["risk_level"],
        fraud_reasons=scoring["fraud_reasons"],
        processing_time_ms=scoring["processing_time_ms"],
        recommended_action=scoring["recommended_action"],
        status=tx_status,
    )


def _flora_event(transaction: Transaction, scoring: dict, flora_precheck) -> dict:
    return {
        "flora_prechecked": True,
        "prechecked_action": flora_precheck.decision.action_type.value,
        "tenant_id": transaction.tenant_id,
        "source": "transaction",
        "event_type": "transaction_scored",
        "correlation_id": transaction.external_id or transaction.id,
        "payload": {
            "transaction_id": transaction.id,
            "amount": transaction.amount,
            "currency": transaction.currency,
            "sender_account": transaction.sender_account,
            "receiver_account": transaction.receiver_account,
            "risk_level": scoring["risk_level"].value,
        },
        "risk_score": scoring["fraud_score"],
    }


@router.post("/score", response_model=TransactionScore, status_code=status.HTTP_200_OK)
async def score_single_transaction(
    payload: TransactionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tx_data, scoring, flora_precheck, _ = await _screen_and_score(db, current_user, payload)
    tx_status = _apply_flora_decision(scoring, flora_precheck)
    transaction, alert = await _persist_scored_transaction(db, tx_data, scoring, tx_status, flora_precheck)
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
    await ws_manager.broadcast({
        "event": "flora_signal_injected",
        "data": {
            "transaction_id": transaction.id,
            "action_type": flora_precheck.decision.action_type.value,
            "confidence": flora_precheck.decision.confidence,
            "watchers": [
                {"name": w.name, "risk_score": w.risk_score, "reasons": w.reasons}
                for w in flora_precheck.watchers
            ],
        },
    }, room="flora")
    await flora_runtime.publish(_flora_event(transaction, scoring, flora_precheck))

    return _score_response(transaction, scoring, tx_status)


@router.post("/batch", response_model=BatchScoreResponse)
async def batch_score(
    payload: BatchScoreRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    start = time.time()
    results = []
    high_risk_count = 0
    flora_events = []

    for tx_create in payload.transactions:
        tx_data, scoring, flora_precheck, _ = await _screen_and_score(db, current_user, tx_create)
        tx_status = _apply_flora_decision(scoring, flora_precheck)
        transaction, alert = await _persist_scored_transaction(db, tx_data, scoring, tx_status, flora_precheck)
        if alert is not None:
            high_risk_count += 1
        results.append(_score_response(transaction, scoring, tx_status))
        flora_events.append(_flora_event(transaction, scoring, flora_precheck))

    await db.commit()
    # Publish only after commit so Flora's worker can see the persisted rows.
    for event in flora_events:
        await flora_runtime.publish(event)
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
    q = scope_query_to_tenant(select(Transaction), Transaction, current_user)
    if risk_level:
        q = q.where(Transaction.risk_level == risk_level)
    if status:
        q = q.where(Transaction.status == status)
    q = q.order_by(desc(Transaction.created_at)).offset(skip).limit(limit)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/{transaction_id}", response_model=TransactionRead)
async def get_transaction(
    transaction_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        scope_query_to_tenant(select(Transaction), Transaction, current_user).where(Transaction.id == transaction_id)
    )
    tx = result.scalar_one_or_none()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return tx
