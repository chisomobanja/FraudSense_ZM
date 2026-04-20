import time
from typing import Dict, Any, Tuple, List
from app.ml.fraud_classifier import fraud_classifier
from app.ml.anomaly_detector import anomaly_detector
from app.ml.behavioral_model import behavioral_model
from app.ml.velocity_engine import velocity_engine
from app.ml.graph_analyzer import graph_analyzer
from app.ml.feature_engineering import extract_features
from app.models.transaction import RiskLevel
from app.config import settings
import structlog

logger = structlog.get_logger()


def _compute_risk_level(score: float) -> RiskLevel:
    if score >= 0.85:
        return RiskLevel.CRITICAL
    elif score >= settings.FRAUD_SCORE_THRESHOLD_HIGH:
        return RiskLevel.HIGH
    elif score >= settings.FRAUD_SCORE_THRESHOLD_MEDIUM:
        return RiskLevel.MEDIUM
    return RiskLevel.LOW


def _recommended_action(risk_level: RiskLevel) -> str:
    return {
        RiskLevel.CRITICAL: "BLOCK — Immediate decline and flag for investigation",
        RiskLevel.HIGH: "REVIEW — Hold transaction, alert analyst",
        RiskLevel.MEDIUM: "MONITOR — Approve with enhanced monitoring",
        RiskLevel.LOW: "APPROVE — Low risk, proceed normally",
    }[risk_level]


async def score_transaction(transaction: Dict[str, Any]) -> Dict[str, Any]:
    start = time.time()

    features = extract_features(transaction)

    classifier_score, classifier_reasons = fraud_classifier.predict(transaction)
    anomaly_score = anomaly_detector.predict(features)
    behavioral_score = behavioral_model.score(features)

    velocity_score, velocity_reasons = await velocity_engine.check(
        account=transaction.get("sender_account", ""),
        amount=float(transaction.get("amount", 0)),
        timestamp=time.time(),
    )

    graph_score, graph_reasons = graph_analyzer.score_account(
        transaction.get("sender_account", "")
    )

    combined_score = (
        classifier_score * 0.45
        + anomaly_score * 0.20
        + velocity_score * 0.20
        + behavioral_score * 0.10
        + graph_score * 0.05
    )
    combined_score = min(combined_score, 1.0)

    # Community intelligence: apply boost and floor for known scammer numbers.
    community_flags = transaction.get("_community_flags") or {}
    community_reasons: List[str] = []
    if community_flags.get("is_flagged"):
        boost = float(community_flags.get("boost", 0.0))
        floor = float(community_flags.get("floor", 0.0))
        combined_score = max(min(combined_score + boost, 1.0), floor)
        community_reasons = community_flags.get("reasons", [])

    all_reasons: List[str] = []
    # Community reasons first — they are the most actionable signal.
    if community_reasons:
        all_reasons.extend(community_reasons)
    if classifier_score > 0.5:
        all_reasons.extend(classifier_reasons)
    if velocity_reasons:
        all_reasons.extend(velocity_reasons)
    if graph_reasons:
        all_reasons.extend(graph_reasons)
    if anomaly_score > 0.7:
        all_reasons.append(f"Statistical anomaly detected (score: {anomaly_score:.2f})")
    if behavioral_score > 0.7:
        all_reasons.append("Behavioral pattern deviation — possible account takeover")

    risk_level = _compute_risk_level(combined_score)
    processing_time = int((time.time() - start) * 1000)

    graph_analyzer.add_transaction(
        sender=transaction.get("sender_account", ""),
        receiver=transaction.get("receiver_account", ""),
        amount=float(transaction.get("amount", 0)),
        tx_id=transaction.get("id", "unknown"),
    )

    return {
        "fraud_score": round(combined_score, 4),
        "anomaly_score": round(anomaly_score, 4),
        "velocity_score": round(velocity_score, 4),
        "classifier_score": round(classifier_score, 4),
        "behavioral_score": round(behavioral_score, 4),
        "graph_score": round(graph_score, 4),
        "risk_level": risk_level,
        "fraud_reasons": all_reasons or ["No specific flags detected"],
        "processing_time_ms": processing_time,
        "recommended_action": _recommended_action(risk_level),
        "model_version": "1.0.0",
    }
