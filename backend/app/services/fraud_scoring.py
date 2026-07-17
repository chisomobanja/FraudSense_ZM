from typing import Any, Dict

from app.ml.anomaly_detector import anomaly_detector
from app.ml.behavioral_model import behavioral_model
from app.ml.feature_engineering import extract_features
from app.ml.fraud_classifier import fraud_classifier
from app.ml.graph_analyzer import graph_analyzer
from app.ml.velocity_engine import velocity_engine
from app.ml.enhanced_classifier import enhanced_classifier
from app.ml.autoencoder_detector import autoencoder_detector
from app.services.scoring_engine import (
    FraudScoringDependencies,
    FraudScoringService,
    ScoreWeights,
    RiskPolicy,
)


class _EnhancedClassifierWrapper:
    def predict(self, transaction: Dict[str, Any]) -> tuple:
        if enhanced_classifier.is_loaded:
            features = extract_features(transaction)
            score, _ = enhanced_classifier.predict_proba(features)
        else:
            score, reasons = fraud_classifier.predict(transaction)
            return score, reasons

        reasons = []
        if score > 0.8:
            reasons.append("Ensemble classifier: very high fraud probability")
        elif score > 0.6:
            reasons.append("Ensemble classifier: elevated fraud probability")
        else:
            reasons.append("Ensemble classifier flagged transaction")

        return score, reasons


class _AutoencoderWrapper:
    def predict(self, features: Any) -> float:
        return autoencoder_detector.predict(features)


enhanced_classifier_wrapper = _EnhancedClassifierWrapper()
autoencoder_wrapper = _AutoencoderWrapper()


fraud_scoring_service = FraudScoringService(
    FraudScoringDependencies(
        feature_extractor=extract_features,
        classifier=enhanced_classifier_wrapper if enhanced_classifier.is_loaded else fraud_classifier,
        anomaly_detector=anomaly_detector,
        behavioral_model=behavioral_model,
        velocity_checker=velocity_engine,
        graph_scorer=graph_analyzer,
    ),
    weights=ScoreWeights.from_settings(),
    risk_policy=RiskPolicy.from_settings(),
)


async def score_transaction(transaction: Dict[str, Any]) -> Dict[str, Any]:
    return await fraud_scoring_service.score_transaction(transaction)
