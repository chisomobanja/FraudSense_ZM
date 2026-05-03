from typing import Any, Dict

from app.ml.anomaly_detector import anomaly_detector
from app.ml.behavioral_model import behavioral_model
from app.ml.feature_engineering import extract_features
from app.ml.fraud_classifier import fraud_classifier
from app.ml.graph_analyzer import graph_analyzer
from app.ml.velocity_engine import velocity_engine
from app.services.scoring_engine import (
    FraudScoringDependencies,
    FraudScoringService,
    ScoreWeights,
    RiskPolicy,
)


fraud_scoring_service = FraudScoringService(
    FraudScoringDependencies(
        feature_extractor=extract_features,
        classifier=fraud_classifier,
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
