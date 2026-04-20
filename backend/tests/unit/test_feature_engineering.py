import numpy as np
import pytest
from app.ml.feature_engineering import extract_features, FEATURE_NAMES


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


def test_extract_features_shape():
    features = extract_features(make_tx())
    assert features.shape == (len(FEATURE_NAMES),)


def test_extract_features_dtypes():
    features = extract_features(make_tx())
    assert features.dtype == np.float32


def test_amount_log():
    features = extract_features(make_tx(amount=1000.0))
    assert abs(features[1] - np.log1p(1000.0)) < 1e-4


def test_vpn_flag():
    f_vpn = extract_features(make_tx(is_vpn=True))
    f_no_vpn = extract_features(make_tx(is_vpn=False))
    assert f_vpn[9] == 1.0
    assert f_no_vpn[9] == 0.0


def test_no_device_fingerprint():
    features = extract_features(make_tx(device_fingerprint=None))
    assert features[11] == 0.0


def test_large_amount_flag():
    features = extract_features(make_tx(amount=15000))
    assert features[14] == 1.0


def test_micro_amount_flag():
    features = extract_features(make_tx(amount=2.0))
    assert features[15] == 1.0


def test_round_amount():
    features = extract_features(make_tx(amount=1000.0))
    assert features[13] == 1.0
