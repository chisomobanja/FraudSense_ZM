import pytest

from app.config import settings
from app.models.transaction import RiskLevel
from app.services.scoring_engine import FraudScoringDependencies, FraudScoringService


class LoadedClassifier:
    is_loaded = True

    def predict(self, transaction):
        return 0.1, []


class StubClassifier:
    def predict(self, transaction):
        return 0.8, ["Classifier signal"]


class StubAnomalyDetector:
    is_loaded = True

    def predict(self, features):
        return 0.9


class StubBehavioralModel:
    is_loaded = True

    def score(self, features):
        return 0.75


class StubVelocityChecker:
    rules = [{"name": "rule"}]

    async def check(self, account, amount, timestamp):
        return 0.4, ["Velocity breach"]


class StubGraphScorer:
    is_loaded = True

    def __init__(self):
        self.added_transactions = []

    def score_account(self, account):
        return 0.3, ["Linked account in risk graph"]

    def add_transaction(self, sender, receiver, amount, tx_id):
        self.added_transactions.append((sender, receiver, amount, tx_id))


class UnloadedClassifier:
    is_loaded = False

    def predict(self, transaction):
        return 0.0, []


class UnloadedAnomalyDetector:
    is_loaded = False

    def predict(self, features):
        return 0.0


class UnloadedBehavioralModel:
    is_loaded = False

    def score(self, features):
        return 0.0


class UnloadedGraphScorer:
    is_loaded = False

    def score_account(self, account):
        return 0.0, []

    def add_transaction(self, sender, receiver, amount, tx_id):
        pass


class StubStrictVelocityChecker:
    rules = [{"name": "rule"}]

    async def check(self, account, amount, timestamp):
        return 0.0, []


@pytest.mark.asyncio
async def test_scoring_service_uses_injected_dependencies():
    graph_scorer = StubGraphScorer()
    service = FraudScoringService(
        FraudScoringDependencies(
            feature_extractor=lambda transaction: {"features": transaction["amount"]},
            classifier=StubClassifier(),
            anomaly_detector=StubAnomalyDetector(),
            behavioral_model=StubBehavioralModel(),
            velocity_checker=StubVelocityChecker(),
            graph_scorer=graph_scorer,
        )
    )

    result = await service.score_transaction(
        {
            "id": "tx-1",
            "amount": 1000,
            "sender_account": "0977123456",
            "receiver_account": "0966789012",
            "_community_flags": {
                "is_flagged": True,
                "boost": 0.2,
                "floor": 0.0,
                "reasons": ["Matched verified community report"],
            },
        }
    )

    assert result["risk_level"] == RiskLevel.HIGH
    assert result["recommended_action"].startswith("REVIEW")
    assert "Matched verified community report" in result["fraud_reasons"]
    assert "Velocity breach" in result["fraud_reasons"]
    assert graph_scorer.added_transactions == [
        ("0977123456", "0966789012", 1000.0, "tx-1")
    ]


@pytest.mark.asyncio
async def test_scoring_service_fails_closed_when_critical_models_missing(monkeypatch):
    monkeypatch.setattr(settings, "STRICT_FRAUD_SCORING", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")

    service = FraudScoringService(
        FraudScoringDependencies(
            feature_extractor=lambda transaction: {"features": transaction["amount"]},
            classifier=UnloadedClassifier(),
            anomaly_detector=UnloadedAnomalyDetector(),
            behavioral_model=UnloadedBehavioralModel(),
            velocity_checker=StubStrictVelocityChecker(),
            graph_scorer=UnloadedGraphScorer(),
        )
    )

    with pytest.raises(RuntimeError, match="critical_fraud_components_missing"):
        await service.score_transaction(
            {
                "id": "tx-1",
                "amount": 1000,
                "sender_account": "0977123456",
                "receiver_account": "0966789012",
            }
        )


@pytest.mark.asyncio
async def test_scoring_service_allows_loaded_classifier_wrapper_in_strict_mode(monkeypatch):
    monkeypatch.setattr(settings, "STRICT_FRAUD_SCORING", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    graph_scorer = StubGraphScorer()

    service = FraudScoringService(
        FraudScoringDependencies(
            feature_extractor=lambda transaction: {"features": transaction["amount"]},
            classifier=LoadedClassifier(),
            anomaly_detector=StubAnomalyDetector(),
            behavioral_model=StubBehavioralModel(),
            velocity_checker=StubVelocityChecker(),
            graph_scorer=graph_scorer,
        )
    )

    result = await service.score_transaction(
        {
            "id": "tx-1",
            "amount": 100,
            "sender_account": "0977123456",
            "receiver_account": "0966789012",
        }
    )

    assert result["risk_level"] == RiskLevel.LOW
    assert graph_scorer.added_transactions == [
        ("0977123456", "0966789012", 100.0, "tx-1")
    ]
