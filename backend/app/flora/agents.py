from dataclasses import dataclass
from typing import Any, Dict

from app.models.flora import FloraActionType
from app.models.transaction import RiskLevel


@dataclass(frozen=True)
class FloraDecision:
    action_type: FloraActionType
    reason: str
    confidence: float
    tags: list[str]


def evaluate_transaction_signal(signal: Dict[str, Any]) -> FloraDecision:
    """
    Deterministic Flora decision helper for transaction-scored events.
    This is intentionally simple so the control plane stays explainable.
    """
    risk_score = float(signal.get("risk_score") or 0.0)
    payload = signal.get("payload") or {}
    risk_level = payload.get("risk_level")
    amount = float(payload.get("amount") or 0.0)
    tags: list[str] = []

    if amount >= 10000:
        tags.append("large_value")
    if payload.get("sender_account") and payload.get("receiver_account"):
        if str(payload.get("sender_account"))[:4] == str(payload.get("receiver_account"))[:4]:
            tags.append("account_hopping")

    if risk_level in {RiskLevel.CRITICAL.value, "critical"} or risk_score >= 0.9:
        return FloraDecision(
            action_type=FloraActionType.BLOCK,
            reason="Critical risk exceeds Flora hard-block threshold.",
            confidence=min(1.0, risk_score + 0.05),
            tags=tags or ["critical_risk"],
        )
    if risk_level in {RiskLevel.HIGH.value, "high"} or risk_score >= 0.75:
        return FloraDecision(
            action_type=FloraActionType.HOLD,
            reason="High risk requires immediate hold for analyst review.",
            confidence=min(1.0, risk_score + 0.03),
            tags=tags or ["high_risk"],
        )
    if risk_score >= 0.5:
        return FloraDecision(
            action_type=FloraActionType.REVIEW,
            reason="Moderate risk should be reviewed before release.",
            confidence=risk_score,
            tags=tags or ["review"],
        )
    return FloraDecision(
        action_type=FloraActionType.ALLOW,
        reason="Risk is within Flora's allow threshold.",
        confidence=max(0.0, 1.0 - risk_score),
        tags=tags or ["allow"],
    )
