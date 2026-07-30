import json
import os
import numpy as np
import pandas as pd
from typing import Dict, Any, List
from datetime import datetime

FEATURE_STATS_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "feature_stats.json")


def compute_historical_stats(transactions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute historical statistics from a list of transactions."""
    if not transactions:
        return {"mean_amount": 0, "std_amount": 1}
    amounts = [float(t.get("amount", 0)) for t in transactions]
    mean_amount = sum(amounts) / len(amounts)
    variance = sum((a - mean_amount) ** 2 for a in amounts) / len(amounts)
    std_amount = variance ** 0.5
    return {
        "mean_amount": mean_amount,
        "std_amount": max(std_amount, 1.0),
    }


def save_feature_stats(stats: Dict[str, Any], path: str = None) -> None:
    """Save feature statistics to disk."""
    if path is None:
        path = FEATURE_STATS_PATH
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(stats, f)


def load_feature_stats(path: str = None) -> Dict[str, Any]:
    """Load feature statistics from disk."""
    if path is None:
        path = FEATURE_STATS_PATH
    if os.path.exists(path):
        with open(path, "r") as f:
            return json.load(f)
    raise FileNotFoundError(
        f"Feature stats not found at {path}. Train models first or provide historical_stats."
    )


MERCHANT_CATEGORIES = {
    "mobile_money_transfer": 0,
    "airtime_purchase": 1,
    "utility_payment": 2,
    "retail_pos": 3,
    "atm_withdrawal": 4,
    "online_payment": 5,
    "bank_transfer": 6,
    "salary_payment": 7,
    "loan_repayment": 8,
    "betting_gambling": 9,
    "crypto_exchange": 10,
    "unknown": 11,
}

PROVIDERS = {
    "mtn": 0,
    "airtel": 1,
    "zamtel": 2,
    "zanaco": 3,
    "fnb": 4,
    "stanbic": 5,
    "absa": 6,
    "unknown": 7,
}

PAYMENT_METHODS = {
    "mobile_money": 0,
    "bank_transfer": 1,
    "card": 2,
    "ussd": 3,
    "app": 4,
}

FEATURE_NAMES = [
    "amount",
    "amount_log",
    "hour_of_day",
    "day_of_week",
    "is_weekend",
    "is_night",
    "merchant_category_enc",
    "payment_method_enc",
    "provider_enc",
    "is_vpn",
    "is_proxy",
    "has_device_fingerprint",
    "amount_zscore",
    "is_round_amount",
    "is_large_amount",
    "is_micro_amount",
    "same_prefix_sender_receiver",
    "sender_account_length",
    "receiver_account_length",
]


from app.ml.normalization import normalize_transaction

def extract_features(transaction: Dict[str, Any], historical_stats: Dict[str, Any] = None) -> np.ndarray:
    """
    Extract features from a transaction.
    If historical_stats is not provided, loads from saved stats file.
    Raises FileNotFoundError if no stats are available.
    """
    # Normalize input to ensure parity between OCR and live API
    transaction = normalize_transaction(transaction)

    if historical_stats is None:
        historical_stats = load_feature_stats()

    # Use transaction timestamp if available, fall back to server time
    tx_ts = transaction.get("timestamp")
    if tx_ts is None or tx_ts == "":
        dt = datetime.utcnow()
    else:
        try:
            if isinstance(tx_ts, (int, float, np.integer, np.floating)):
                dt = datetime.fromtimestamp(float(tx_ts))
            elif isinstance(tx_ts, str):
                ts_text = tx_ts.strip()
                try:
                    numeric_ts = float(ts_text)
                    dt = datetime.fromtimestamp(numeric_ts)
                except ValueError:
                    dt = datetime.fromisoformat(ts_text)
            else:
                dt = tx_ts
        except Exception:
            dt = datetime.utcnow()

    hour = dt.hour
    dow = dt.weekday()

    amount = transaction["amount"]
    amount_log = np.log1p(amount)
    is_weekend = 1 if dow >= 5 else 0
    is_night = 1 if hour < 6 or hour >= 22 else 0

    mc_raw = transaction["merchant_category"]
    merchant_category_enc = MERCHANT_CATEGORIES.get(mc_raw, MERCHANT_CATEGORIES["unknown"])

    pm_raw = transaction["payment_method"]
    payment_method_enc = PAYMENT_METHODS.get(pm_raw, 0)

    provider_raw = transaction["provider"]
    provider_enc = PROVIDERS.get(provider_raw, PROVIDERS["unknown"])

    is_vpn = int(transaction["is_vpn"])
    is_proxy = int(transaction["is_proxy"])
    has_device = 1 if transaction.get("device_fingerprint") else 0

    mean_amount = historical_stats["mean_amount"]
    std_amount = historical_stats["std_amount"]
    amount_zscore = (amount - mean_amount) / max(std_amount, 1)

    is_round = 1 if amount % 100 == 0 else 0
    is_large = 1 if amount > 10000 else 0
    is_micro = 1 if amount < 5 else 0

    sender = str(transaction.get("sender_account", "") or "")
    receiver = str(transaction.get("receiver_account", "") or "")
    same_prefix = 1 if len(sender) > 3 and sender[:3] == receiver[:3] else 0

    features = np.array([
        amount,
        amount_log,
        hour,
        dow,
        is_weekend,
        is_night,
        merchant_category_enc,
        payment_method_enc,
        provider_enc,
        is_vpn,
        is_proxy,
        has_device,
        amount_zscore,
        is_round,
        is_large,
        is_micro,
        same_prefix,
        len(sender),
        len(receiver),
    ], dtype=np.float32)

    return features


def build_dataframe(transactions: List[Dict[str, Any]], historical_stats: Dict[str, Any] = None) -> pd.DataFrame:
    if historical_stats is None:
        historical_stats = load_feature_stats()
    rows = [extract_features(t, historical_stats) for t in transactions]
    return pd.DataFrame(rows, columns=FEATURE_NAMES)
