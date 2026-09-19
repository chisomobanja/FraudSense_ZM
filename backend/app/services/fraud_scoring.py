from typing import Any, Dict, Optional
import time

from app.ml.anomaly_detector import anomaly_detector
from app.ml.behavioral_model import behavioral_model
from app.ml.feature_engineering import extract_features
from app.ml.fraud_classifier import fraud_classifier
from app.ml.graph_analyzer import graph_analyzer
from app.ml.velocity_engine import velocity_engine
from app.ml.enhanced_classifier import enhanced_classifier
from app.ml.autoencoder_detector import autoencoder_detector
from app.ml.ab_testing import ab_testing, ABTestResult
from app.ml.drift_detector import drift_detector
from app.services.scoring_engine import (
    FraudScoringDependencies,
    FraudScoringService,
    ScoreWeights,
    RiskPolicy,
)


class _ClassifierRouter:
    @property
    def is_loaded(self) -> bool:
        return bool(enhanced_classifier.is_loaded or fraud_classifier.is_loaded)

    @property
    def decision_threshold(self) -> float | None:
        """Tuned operational threshold of the XGBoost classifier, if it drives the score."""
        if enhanced_classifier.is_loaded or not fraud_classifier.is_loaded:
            return None
        if not getattr(fraud_classifier, "threshold_tuned", False):
            return None
        return fraud_classifier.decision_threshold

    def predict(self, transaction: Dict[str, Any]) -> tuple:
        if enhanced_classifier.is_loaded:
            features = extract_features(transaction)
            score, _ = enhanced_classifier.predict_proba(features)
            reasons = []
            if score > 0.8:
                reasons.append("Ensemble classifier: very high fraud probability")
            elif score > 0.6:
                reasons.append("Ensemble classifier: elevated fraud probability")
            else:
                reasons.append("Ensemble classifier flagged transaction")
            return score, reasons
        return fraud_classifier.predict(transaction)


fraud_scoring_service = FraudScoringService(
    FraudScoringDependencies(
        feature_extractor=extract_features,
        classifier=_ClassifierRouter(),
        anomaly_detector=anomaly_detector,
        behavioral_model=behavioral_model,
        velocity_checker=velocity_engine,
        graph_scorer=graph_analyzer,
    ),
    weights=ScoreWeights.from_settings(),
    risk_policy=RiskPolicy.from_settings(),
)


async def score_transaction(
    transaction: Dict[str, Any],
    transaction_id: Optional[str] = None,
) -> Dict[str, Any]:
    ab_group = "control"
    if transaction_id and ab_testing.is_enabled():
        ab_group = ab_testing.assign_to_group(transaction_id)

    start = time.time()
    scoring = await fraud_scoring_service.score_transaction(transaction)
    processing_ms = int((time.time() - start) * 1000)

    if transaction_id and ab_testing.is_enabled():
        ab_testing.record_result(ABTestResult(
            transaction_id=transaction_id,
            assigned_to=ab_group,
            control_score=scoring["fraud_score"],
            challenger_score=scoring["fraud_score"],
            control_version=ab_testing.get_control_version(),
            challenger_version=ab_testing.get_challenger_version(),
            risk_level=scoring["risk_level"],
            processing_time_ms=processing_ms,
        ))

    return scoring
