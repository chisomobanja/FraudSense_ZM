import pytest

from app.models.transaction import RiskLevel
from app.services.scoring_engine import FraudScoringDependencies, FraudScoringService


class StubClassifier:
    def predict(self, transaction):
        return 0.8, ["Classifier signal"]


class StubAnomalyDetector:
    def predict(self, features):
        return 0.9


class StubBehavioralModel:
    def score(self, features):
        return 0.75


class StubVelocityChecker:
    async def check(self, account, amount, timestamp):
        return 0.4, ["Velocity breach"]


class StubGraphScorer:
    def __init__(self):
        self.added_transactions = []

    def score_account(self, account):
        return 0.3, ["Linked account in risk graph"]

    def add_transaction(self, sender, receiver, amount, tx_id):
        self.added_transactions.append((sender, receiver, amount, tx_id))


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
                "boost": 0.05,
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
