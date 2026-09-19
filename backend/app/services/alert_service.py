from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Dict, Any
from app.models.alert import Alert, AlertType, AlertStatus
from app.models.technique import FraudTechnique
from app.models.case import Case, CasePriority, CaseStatus
from datetime import datetime
import random
from app.ml.technique_mapping import technique_for_alert_type, technique_for_gap_detector
import structlog

logger = structlog.get_logger()


def _priority_from_score(score: float) -> int:
    if score >= 0.9:
        return 1
    elif score >= 0.75:
        return 2
    elif score >= 0.5:
        return 3
    return 4


def _alert_type_from_reasons(reasons: list, transaction: dict) -> AlertType:
    reasons_str = " ".join(reasons).lower()
    if "velocity" in reasons_str or "transactions in" in reasons_str:
        return AlertType.VELOCITY_BREACH
    if "takeover" in reasons_str or "behavioral" in reasons_str:
        return AlertType.ACCOUNT_TAKEOVER
    if "fraud ring" in reasons_str or "network" in reasons_str or "connectivity" in reasons_str:
        return AlertType.FRAUD_RING
    if "anomaly" in reasons_str:
        return AlertType.ANOMALY_DETECTED
    if "vpn" in reasons_str or "proxy" in reasons_str:
        return AlertType.UNUSUAL_LOCATION
    if transaction.get("amount", 0) > 10000:
        return AlertType.LARGE_TRANSACTION
    return AlertType.HIGH_RISK_TRANSACTION


def _technique_for_scoring_result(scoring_result: Dict[str, Any], alert_type: AlertType) -> str | None:
    gap_flags = scoring_result.get("gap_flags") or scoring_result.get("_gap_flags") or {}
    if gap_flags:
        ranked = sorted(
            gap_flags.items(),
            key=lambda item: float((item[1] or {}).get("score", 0.0)),
            reverse=True,
        )
        for detector_name, _result in ranked:
            technique_id = technique_for_gap_detector(detector_name)
            if technique_id:
                return technique_id
    return technique_for_alert_type(alert_type)


async def create_fraud_alert(
    db: AsyncSession,
    transaction,
    scoring_result: Dict[str, Any],
) -> Alert:
    alert_type = _alert_type_from_reasons(
        scoring_result.get("fraud_reasons", []),
        {"amount": transaction.amount},
    )

    title_map = {
        AlertType.VELOCITY_BREACH: f"Velocity breach on account {transaction.sender_account[:8]}***",
        AlertType.ACCOUNT_TAKEOVER: f"Possible account takeover: {transaction.sender_account[:8]}***",
        AlertType.FRAUD_RING: f"Fraud ring activity detected: {transaction.sender_account[:8]}***",
        AlertType.ANOMALY_DETECTED: f"Statistical anomaly: {transaction.amount} {transaction.currency} transaction",
        AlertType.UNUSUAL_LOCATION: f"Unusual location/VPN: {transaction.sender_account[:8]}***",
        AlertType.LARGE_TRANSACTION: f"Large transaction flagged: {transaction.amount} {transaction.currency}",
        AlertType.HIGH_RISK_TRANSACTION: f"High-risk transaction: score {scoring_result['fraud_score']:.0%}",
    }

    technique_public_id = _technique_for_scoring_result(scoring_result, alert_type)
    technique_db_id = None
    if technique_public_id:
        result = await db.execute(
            select(FraudTechnique.id).where(FraudTechnique.technique_id == technique_public_id)
        )
        technique_db_id = result.scalar_one_or_none()
        if not technique_db_id:
            logger.warning(
                "fraud_technique_mapping_missing",
                alert_type=alert_type.value,
                technique_id=technique_public_id,
            )

    alert = Alert(
        transaction_id=transaction.id,
        tenant_id=transaction.tenant_id,
        technique_id=technique_db_id,
        alert_type=alert_type,
        status=AlertStatus.OPEN,
        fraud_score=scoring_result["fraud_score"],
        priority=_priority_from_score(scoring_result["fraud_score"]),
        title=title_map.get(alert_type, "Fraud alert"),
        description="\n".join(scoring_result.get("fraud_reasons", [])),
        alert_metadata={
            "transaction_amount": transaction.amount,
            "currency": transaction.currency,
            "sender": transaction.sender_account,
            "receiver": transaction.receiver_account,
            "anomaly_score": scoring_result.get("anomaly_score"),
            "velocity_score": scoring_result.get("velocity_score"),
        },
    )
    db.add(alert)
    await db.flush()
    return alert


async def escalate_alert_to_case(
    db: AsyncSession,
    transaction,
    alert: Alert | None,
    *,
    source: str = "flora",
) -> Case:
    """Attach a blocked transaction's alert to an open case for the sender account.

    Blocked transactions previously only got a case when Flora replayed the event;
    live scoring (the path that actually declines money) never opened one, so blocked
    scams sat in the alert queue with nobody assigned to investigate.
    """
    existing = await db.execute(
        select(Case).where(
            Case.tenant_id == transaction.tenant_id,
            Case.subject_account == transaction.sender_account,
            Case.status.in_([CaseStatus.OPEN, CaseStatus.INVESTIGATING, CaseStatus.ESCALATED]),
        ).order_by(Case.created_at.desc()).limit(1)
    )
    case = existing.scalars().first()
    if case is None:
        case = Case(
            case_number=f"FS-{datetime.utcnow().year}-{random.randint(10000, 99999)}",
            tenant_id=transaction.tenant_id,
            title=f"Flora escalation for {transaction.sender_account[:8]}***",
            description="Flora escalated a high-risk transaction into a case.",
            status=CaseStatus.OPEN,
            priority=CasePriority.CRITICAL,
            subject_account=transaction.sender_account,
            suspect_accounts=[transaction.sender_account, transaction.receiver_account],
            tags=["flora", "auto-escalation", source],
            total_amount_at_risk=transaction.amount,
            transaction_count=1,
        )
        db.add(case)
        await db.flush()
    else:
        case.total_amount_at_risk = float(case.total_amount_at_risk or 0.0) + float(transaction.amount or 0.0)
        case.transaction_count = int(case.transaction_count or 0) + 1
        suspects = list(case.suspect_accounts or [])
        for account in (transaction.sender_account, transaction.receiver_account):
            if account and account not in suspects:
                suspects.append(account)
        case.suspect_accounts = suspects
    if alert is not None:
        alert.case_id = case.id
        alert.status = AlertStatus.ESCALATED
        db.add(alert)
    return case
