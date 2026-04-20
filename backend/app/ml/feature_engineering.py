import numpy as np
import pandas as pd
from typing import Dict, Any, List
from datetime import datetime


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


def extract_features(transaction: Dict[str, Any], historical_stats: Dict[str, Any] = None) -> np.ndarray:
    hour = datetime.utcnow().hour
    dow = datetime.utcnow().weekday()

    amount = float(transaction.get("amount", 0))
    amount_log = np.log1p(amount)
    is_weekend = 1 if dow >= 5 else 0
    is_night = 1 if hour < 6 or hour >= 22 else 0

    mc_raw = str(transaction.get("merchant_category", "unknown") or "unknown").lower()
    merchant_category_enc = MERCHANT_CATEGORIES.get(mc_raw, MERCHANT_CATEGORIES["unknown"])

    pm_raw = str(transaction.get("payment_method", "mobile_money") or "mobile_money").lower()
    payment_method_enc = PAYMENT_METHODS.get(pm_raw, 0)

    provider_raw = str(transaction.get("provider", "unknown") or "unknown").lower()
    provider_enc = PROVIDERS.get(provider_raw, PROVIDERS["unknown"])

    is_vpn = int(bool(transaction.get("is_vpn", False)))
    is_proxy = int(bool(transaction.get("is_proxy", False)))
    has_device = 1 if transaction.get("device_fingerprint") else 0

    mean_amount = historical_stats.get("mean_amount", 500) if historical_stats else 500
    std_amount = historical_stats.get("std_amount", 1000) if historical_stats else 1000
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


def build_dataframe(transactions: List[Dict[str, Any]]) -> pd.DataFrame:
    rows = [extract_features(t) for t in transactions]
    return pd.DataFrame(rows, columns=FEATURE_NAMES)
