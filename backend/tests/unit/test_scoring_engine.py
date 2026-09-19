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


class TunedClassifier:
    is_loaded = True
    decision_threshold = 0.99

    def __init__(self, score):
        self._score = score

    def predict(self, transaction):
        return self._score, ["Classifier signal"]


def _quiet_service(classifier):
    class Quiet:
        rules = [{"name": "rule"}]

        async def check(self, account, amount, timestamp):
            return 0.0, []

    class QuietGraph(StubGraphScorer):
        def score_account(self, account):
            return 0.0, []

    class QuietAnomaly:
        is_loaded = True

        def predict(self, features):
            return 0.0

    class QuietBehavioral:
        is_loaded = True

        def score(self, features):
            return 0.0

    return FraudScoringService(FraudScoringDependencies(
        feature_extractor=lambda t: t, classifier=classifier, anomaly_detector=QuietAnomaly(),
        behavioral_model=QuietBehavioral(), velocity_checker=Quiet(), graph_scorer=QuietGraph(),
    ))


@pytest.mark.asyncio
async def test_classifier_hit_at_tuned_threshold_escalates_to_high():
    tx = {"id": "t", "amount": 900, "sender_account": "0977123456", "receiver_account": "0966789012"}
    flagged = await _quiet_service(TunedClassifier(0.995)).score_transaction(tx)
    # 0.35 * 0.995 alone would have been LOW, i.e. approved.
    assert flagged["risk_level"] == RiskLevel.HIGH
    assert any("tuned operational threshold" in r for r in flagged["fraud_reasons"])

    below = await _quiet_service(TunedClassifier(0.9)).score_transaction(tx)
    assert below["risk_level"] != RiskLevel.HIGH


@pytest.mark.asyncio
async def test_impossible_travel_alone_holds_the_transaction():
    from app.config import settings as cfg
    tx = {
        "id": "t", "amount": 900, "sender_account": "0977123456", "receiver_account": "0966789012",
        "_gap_flags": {"impossible_travel": {
            "score": 1.0, "reasons": ["Impossible travel: 289km in 0.1h"],
            "boost": cfg.GAP_DETECTOR_IMPOSSIBLE_TRAVEL_BOOST, "floor": cfg.GAP_DETECTOR_IMPOSSIBLE_TRAVEL_FLOOR,
        }},
    }
    result = await _quiet_service(TunedClassifier(0.0)).score_transaction(tx)
    assert result["risk_level"] == RiskLevel.HIGH
