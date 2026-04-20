"""
Train ML models on synthetic African mobile money transaction data,
optionally augmented with real Zambian fraud patterns from community reports.

Usage:
  python train_models.py           # skip if models already exist
  python train_models.py --force   # always retrain (used by the retrain API)
"""
import os
import sys
import json
import argparse
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.config import settings
from app.ml.feature_engineering import extract_features, MERCHANT_CATEGORIES, PROVIDERS, PAYMENT_METHODS

MODEL_DIR = settings.ML_MODELS_PATH
os.makedirs(MODEL_DIR, exist_ok=True)

CLASSIFIER_PATH = os.path.join(MODEL_DIR, "fraud_classifier.pkl")
ANOMALY_PATH = os.path.join(MODEL_DIR, "anomaly_detector.pkl")
BEHAVIORAL_PATH = os.path.join(MODEL_DIR, "behavioral_model.pkl")
COMMUNITY_INTEL_PATH = os.path.join(MODEL_DIR, "community_intel.json")

parser = argparse.ArgumentParser()
parser.add_argument("--force", action="store_true", help="Retrain even if models exist")
args = parser.parse_args()

ALL_EXIST = all(os.path.exists(p) for p in [CLASSIFIER_PATH, ANOMALY_PATH, BEHAVIORAL_PATH])
if ALL_EXIST and not args.force:
    print("==> All ML models already trained. Skipping. (use --force to retrain)")
    sys.exit(0)

print("==> Generating synthetic African mobile money transaction data...")

rng = np.random.default_rng(42)
N = 50_000
FRAUD_RATE = 0.06

providers = list(PROVIDERS.keys())
merchants = list(MERCHANT_CATEGORIES.keys())
methods = list(PAYMENT_METHODS.keys())
zambian_cities = ["Lusaka", "Kitwe", "Ndola", "Livingstone", "Kabwe", "Chipata", "Mufulira"]


def zambian_phone():
    prefix = rng.choice(["097", "096", "095", "077", "076"])
    return prefix + "".join([str(rng.integers(0, 10)) for _ in range(7)])


def gen_transaction(is_fraud: bool) -> dict:
    if is_fraud:
        amount = float(rng.choice([
            rng.uniform(5000, 50000),
            rng.uniform(1, 10),
            rng.uniform(9990, 10010),
        ]))
        hour = int(rng.choice([1, 2, 3, 23, 0]))
        provider = rng.choice(["mtn", "airtel", "zamtel"])
        merchant = rng.choice(["betting_gambling", "crypto_exchange", "mobile_money_transfer", "atm_withdrawal"])
        is_vpn = rng.random() > 0.3
        is_proxy = rng.random() > 0.4
        method = "mobile_money"
        city = rng.choice(zambian_cities + ["Unknown", "Foreign"])
    else:
        amount = float(rng.lognormal(5.5, 1.2))
        amount = max(1.0, min(amount, 8000))
        hour = int(rng.integers(7, 21))
        provider = rng.choice(providers)
        merchant = rng.choice(merchants)
        is_vpn = rng.random() > 0.97
        is_proxy = rng.random() > 0.98
        method = rng.choice(methods)
        city = rng.choice(zambian_cities)

    return {
        "amount": amount,
        "currency": "ZMW",
        "sender_account": zambian_phone(),
        "receiver_account": zambian_phone(),
        "merchant_category": merchant,
        "payment_method": method,
        "provider": provider,
        "ip_address": f"196.{rng.integers(0,255)}.{rng.integers(0,255)}.{rng.integers(1,254)}",
        "device_fingerprint": f"dev_{rng.integers(1000, 9999)}" if rng.random() > 0.1 else None,
        "location_country": "ZM",
        "location_city": city,
        "is_vpn": bool(is_vpn),
        "is_proxy": bool(is_proxy),
        "_hour_override": hour,
    }


# ── Community-informed fraud patterns ─────────────────────────────────────────
# Each verified community report generates SAMPLES_PER_REPORT additional fraud
# training examples whose transaction properties match the reported category.
SAMPLES_PER_REPORT = 50

CATEGORY_PATTERNS = {
    "mobile_money_fraud": {
        "merchants": ["mobile_money_transfer", "airtime_purchase"],
        "method": "mobile_money",
        "providers": ["mtn", "airtel", "zamtel"],
        "amount_fn": lambda: float(rng.uniform(2000, 50000)),
        "hour_fn": lambda: int(rng.choice([0, 1, 2, 3, 22, 23])),
        "vpn_prob": 0.55,
        "proxy_prob": 0.45,
    },
    "impersonation": {
        "merchants": ["mobile_money_transfer", "utility_payment"],
        "method": "mobile_money",
        "providers": ["mtn", "airtel"],
        "amount_fn": lambda: float(rng.uniform(5000, 100000)),
        "hour_fn": lambda: int(rng.integers(9, 17)),
        "vpn_prob": 0.25,
        "proxy_prob": 0.20,
    },
    "phishing": {
        "merchants": ["online_payment", "mobile_money_transfer"],
        "method": "mobile_money",
        "providers": ["mtn", "airtel", "zanaco"],
        "amount_fn": lambda: float(rng.choice([
            rng.uniform(1, 50),     # test transaction
            rng.uniform(3000, 30000),
        ])),
        "hour_fn": lambda: int(rng.integers(0, 24)),
        "vpn_prob": 0.80,
        "proxy_prob": 0.70,
    },
    "investment_scam": {
        "merchants": ["online_payment", "bank_transfer"],
        "method": "bank_transfer",
        "providers": ["zanaco", "fnb", "stanbic"],
        "amount_fn": lambda: float(rng.uniform(10000, 500000)),
        "hour_fn": lambda: int(rng.integers(8, 21)),
        "vpn_prob": 0.35,
        "proxy_prob": 0.30,
    },
    "loan_fraud": {
        "merchants": ["mobile_money_transfer", "airtime_purchase"],
        "method": "mobile_money",
        "providers": ["mtn", "airtel"],
        "amount_fn": lambda: float(rng.uniform(100, 5000)),
        "hour_fn": lambda: int(rng.integers(6, 22)),
        "vpn_prob": 0.20,
        "proxy_prob": 0.15,
    },
    "other": {
        "merchants": ["mobile_money_transfer", "atm_withdrawal"],
        "method": "mobile_money",
        "providers": ["mtn", "airtel", "zamtel"],
        "amount_fn": lambda: float(rng.uniform(500, 20000)),
        "hour_fn": lambda: int(rng.integers(0, 24)),
        "vpn_prob": 0.40,
        "proxy_prob": 0.35,
    },
}


def gen_community_fraud_sample(category: str) -> dict:
    pattern = CATEGORY_PATTERNS.get(category, CATEGORY_PATTERNS["other"])
    hour = pattern["hour_fn"]()
    return {
        "amount": pattern["amount_fn"](),
        "currency": "ZMW",
        "sender_account": zambian_phone(),
        "receiver_account": zambian_phone(),
        "merchant_category": rng.choice(pattern["merchants"]),
        "payment_method": pattern["method"],
        "provider": rng.choice(pattern["providers"]),
        "ip_address": f"196.{rng.integers(0,255)}.{rng.integers(0,255)}.{rng.integers(1,254)}",
        "device_fingerprint": None if rng.random() > 0.6 else f"dev_{rng.integers(1000, 9999)}",
        "location_country": "ZM",
        "location_city": rng.choice(zambian_cities + ["Unknown"]),
        "is_vpn": bool(rng.random() < pattern["vpn_prob"]),
        "is_proxy": bool(rng.random() < pattern["proxy_prob"]),
        "_hour_override": hour,
    }


# ── Base synthetic dataset ─────────────────────────────────────────────────────
print(f"  Generating {N} base transactions ({int(N * FRAUD_RATE)} fraud)...")
is_fraud_arr = rng.random(N) < FRAUD_RATE
transactions = [gen_transaction(bool(f)) for f in is_fraud_arr]
labels = list(is_fraud_arr.astype(int))

# ── Community-augmented fraud samples ─────────────────────────────────────────
community_transactions = []
community_labels = []

if os.path.exists(COMMUNITY_INTEL_PATH):
    with open(COMMUNITY_INTEL_PATH) as f:
        community_reports = json.load(f)

    if community_reports:
        print(f"  Found {len(community_reports)} verified community reports. Augmenting training data...")
        for report in community_reports:
            category = report.get("category", "other")
            # Weight by upvotes: more-upvoted reports generate more samples.
            weight = min(1 + report.get("upvotes", 0), 5)
            n_samples = SAMPLES_PER_REPORT * weight
            for _ in range(n_samples):
                community_transactions.append(gen_community_fraud_sample(category))
                community_labels.append(1)

        print(f"  Added {len(community_transactions)} community-derived fraud samples.")
    else:
        print("  No verified community reports yet. Training on synthetic data only.")
else:
    print("  No community intel file found. Training on synthetic data only.")

all_transactions = transactions + community_transactions
all_labels = labels + community_labels

# ── Feature extraction ─────────────────────────────────────────────────────────
print(f"  Total training set: {len(all_transactions)} samples")
import datetime as dt
feature_rows = []
for tx in all_transactions:
    feat = extract_features(tx)
    if "_hour_override" in tx:
        feat[2] = tx["_hour_override"]
    feature_rows.append(feat)

X = np.array(feature_rows, dtype=np.float32)
y = np.array(all_labels)

print(f"  Dataset: {X.shape}, fraud rate: {y.mean():.2%}")

# ── Train models ──────────────────────────────────────────────────────────────
print("==> Training XGBoost fraud classifier...")
from app.ml.fraud_classifier import fraud_classifier
metrics = fraud_classifier.train(X, y)
print(f"  Metrics: precision={metrics['precision']:.3f} recall={metrics['recall']:.3f} f1={metrics['f1']:.3f} auc={metrics['auc']:.3f}")

print("==> Training Isolation Forest anomaly detector...")
from app.ml.anomaly_detector import anomaly_detector
anon_metrics = anomaly_detector.train(X)
print(f"  Anomaly rate: {anon_metrics['anomaly_rate']:.2%}")

print("==> Training behavioral model...")
from app.ml.behavioral_model import behavioral_model
behavioral_model.train(X)

all_metrics = {
    "fraud_classifier": metrics,
    "anomaly_detector": anon_metrics,
    "trained_on": len(all_transactions),
    "community_samples": len(community_transactions),
    "community_reports_used": len(community_reports) if os.path.exists(COMMUNITY_INTEL_PATH) else 0,
    "fraud_rate": float(y.mean()),
}

metrics_path = os.path.join(MODEL_DIR, "metrics.json")
with open(metrics_path, "w") as f:
    json.dump(all_metrics, f, indent=2)

print(f"==> All models trained and saved to {MODEL_DIR}")
if community_transactions:
    print(f"    Community contribution: {len(community_transactions)} fraud samples from {all_metrics['community_reports_used']} verified reports")
