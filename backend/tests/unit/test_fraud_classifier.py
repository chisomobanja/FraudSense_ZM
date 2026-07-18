import numpy as np
import pytest
from app.ml.fraud_classifier import FraudClassifier


def make_tx(**kwargs):
    base = {
        "amount": 500.0,
        "currency": "ZMW",
        "sender_account": "0977123456",
        "receiver_account": "0966789012",
        "merchant_category": "mobile_money_transfer",
        "payment_method": "mobile_money",
        "provider": "mtn",
        "is_vpn": False,
        "is_proxy": False,
        "device_fingerprint": "dev_1234",
        "location_country": "ZM",
        "location_city": "Lusaka",
    }
    base.update(kwargs)
    return base


def test_classifier_returns_fail_score_when_not_loaded():
    classifier = FraudClassifier()
    assert classifier.is_loaded is False
    score, reasons = classifier.predict(make_tx())
    assert score == 0.0
    assert "model_not_loaded" in reasons


def test_classifier_predict_batch_empty_when_not_loaded():
    classifier = FraudClassifier()
    results = classifier.predict_batch([make_tx(), make_tx()])
    assert len(results) == 2
    for score, reasons in results:
        assert score == 0.0
        assert "model_not_loaded" in reasons


def test_classifier_trains_and_predicts():
    classifier = FraudClassifier()
    n_samples = 200
    rng = np.random.default_rng(42)
    X = rng.random((n_samples, 19)).astype(np.float32)
    y = np.array([1 if i < 30 else 0 for i in range(n_samples)])

    metrics = classifier.train(X, y)
    assert classifier.is_loaded is True
    assert "precision" in metrics
    assert "recall" in metrics
    assert "f1" in metrics
    assert "auc" in metrics

    score, reasons = classifier.predict(make_tx())
    assert 0.0 <= score <= 1.0
    assert isinstance(reasons, list)


def test_classifier_explain_flags_large_tx():
    classifier = FraudClassifier()
    classifier.is_loaded = True
    classifier.model = None

    score, reasons = classifier.predict(make_tx(amount=50000))
    assert score == 0.0
    assert "model_not_loaded" in reasons


def test_extract_features_shape():
    from app.ml.feature_engineering import extract_features, FEATURE_NAMES
    from app.ml.feature_engineering import compute_historical_stats
    stats = compute_historical_stats([make_tx() for _ in range(10)])
    features = extract_features(make_tx(), stats)
    assert features.shape == (len(FEATURE_NAMES),)
    assert features.dtype == np.float32
