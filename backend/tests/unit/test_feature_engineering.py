import numpy as np
import pytest
from app.ml.feature_engineering import extract_features, FEATURE_NAMES, compute_historical_stats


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
    }
    base.update(kwargs)
    return base


@pytest.fixture
def historical_stats():
    """Create historical stats for testing."""
    transactions = [make_tx() for _ in range(10)]
    return compute_historical_stats(transactions)


def test_extract_features_shape(historical_stats):
    features = extract_features(make_tx(), historical_stats)
    assert features.shape == (len(FEATURE_NAMES),)


def test_extract_features_dtypes(historical_stats):
    features = extract_features(make_tx(), historical_stats)
    assert features.dtype == np.float32


def test_amount_log(historical_stats):
    features = extract_features(make_tx(amount=1000.0), historical_stats)
    assert abs(features[1] - np.log1p(1000.0)) < 1e-4


def test_vpn_flag(historical_stats):
    f_vpn = extract_features(make_tx(is_vpn=True), historical_stats)
    f_no_vpn = extract_features(make_tx(is_vpn=False), historical_stats)
    assert f_vpn[9] == 1.0
    assert f_no_vpn[9] == 0.0


def test_no_device_fingerprint(historical_stats):
    features = extract_features(make_tx(device_fingerprint=None), historical_stats)
    assert features[11] == 0.0


def test_large_amount_flag(historical_stats):
    features = extract_features(make_tx(amount=15000), historical_stats)
    assert features[14] == 1.0


def test_micro_amount_flag(historical_stats):
    features = extract_features(make_tx(amount=2.0), historical_stats)
    assert features[15] == 1.0


def test_round_amount(historical_stats):
    features = extract_features(make_tx(amount=1000.0), historical_stats)
    assert features[13] == 1.0
