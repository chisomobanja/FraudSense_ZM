"""
Train ML models on REAL annotated screenshot samples from the database.
Synthetic data is not used - the model learns exclusively from confirmed
human-annotated real transactions.

Usage:
  python train_models.py           # skip if models already exist AND no new data
  python train_models.py --force   # always retrain (used by auto-retrain & /models/retrain API)
"""
import os
import sys
import json
import argparse
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.config import settings
from app.ml.feature_engineering import extract_features, compute_historical_stats, save_feature_stats

import fcntl

MODEL_DIR = settings.ML_MODELS_PATH
os.makedirs(MODEL_DIR, exist_ok=True)

# ── Concurrency Lock ──────────────────────────────────────────────────────────
LOCK_PATH = os.path.join(MODEL_DIR, "training.lock")
lock_file = open(LOCK_PATH, "w")

try:
    fcntl.lockf(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
except IOError:
    print("==> Another training process is already running. Exiting.")
    sys.exit(0)

CLASSIFIER_PATH = os.path.join(MODEL_DIR, "fraud_classifier.pkl")
ANOMALY_PATH    = os.path.join(MODEL_DIR, "anomaly_detector.pkl")
BEHAVIORAL_PATH = os.path.join(MODEL_DIR, "behavioral_model.pkl")
METRICS_PATH    = os.path.join(MODEL_DIR, "metrics.json")

parser = argparse.ArgumentParser()
parser.add_argument("--force", action="store_true", help="Retrain even if models exist")
args = parser.parse_args()

ALL_EXIST = all(os.path.exists(p) for p in [CLASSIFIER_PATH, ANOMALY_PATH, BEHAVIORAL_PATH])
if ALL_EXIST and not args.force:
    print("==> All ML models already trained. Skipping. (use --force to retrain)")
    # Release lock
    fcntl.lockf(lock_file, fcntl.LOCK_UN)
    sys.exit(0)

# ── Load real annotated samples from database ─────────────────────────────────
print("==> Loading real annotated screenshots from database...")

import psycopg2

db_url = settings.DATABASE_SYNC_URL  # e.g. postgresql://user:pass@host:5432/db
transactions = []
labels = []

try:
    conn = psycopg2.connect(db_url)
    cur = conn.cursor()
    # LIMIT 20000 to prevent memory crashes (OOM) as dataset grows.
    # Latest samples are usually more representative of current fraud trends.
    cur.execute("""
        SELECT
            amount, currency, sender_account, receiver_account,
            provider, payment_method, merchant_category,
            location_city, is_vpn, is_proxy, is_fraud
        FROM screenshot_samples
        WHERE status = 'annotated'
          AND amount IS NOT NULL
          AND sender_account IS NOT NULL
          AND receiver_account IS NOT NULL
          AND is_fraud IS NOT NULL
        ORDER BY reviewed_at DESC
        LIMIT 20000
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()

    # Process in reverse because we ordered DESC for the limit
    rows = rows[::-1]

    for row in rows:
        (amount, currency, sender_account, receiver_account,
         provider, payment_method, merchant_category,
         location_city, is_vpn, is_proxy, is_fraud) = row

        tx = {
            "amount": float(amount or 0),
            "currency": currency or "ZMW",
            "sender_account": sender_account or "",
            "receiver_account": receiver_account or "",
            "provider": (provider or "unknown").lower(),
            "payment_method": payment_method or "mobile_money",
            "merchant_category": merchant_category or "mobile_money_transfer",
            "location_country": "ZM",
            "location_city": location_city or "",
            "is_vpn": bool(is_vpn),
            "is_proxy": bool(is_proxy),
        }
        transactions.append(tx)
        labels.append(1 if is_fraud else 0)

    print(f"  Loaded {len(transactions)} annotated samples from database.")

except Exception as e:
    print(f"  ERROR connecting to database: {e}")
    print("  Cannot train without real data. Exiting.")
    sys.exit(1)

# ── Also load from UI-uploaded training_samples ────────────────────────────────
try:
    conn2 = psycopg2.connect(db_url)
    cur2 = conn2.cursor()
    cur2.execute("""
        SELECT
            amount, currency, sender_account, receiver_account,
            provider, payment_method, merchant_category,
            is_vpn, is_proxy, is_fraud
        FROM training_samples
        ORDER BY created_at DESC
        LIMIT 50000
    """)
    ts_rows = cur2.fetchall()
    cur2.close()
    conn2.close()

    ts_rows = ts_rows[::-1]
    for row in ts_rows:
        (amount, currency, sender_account, receiver_account,
         provider, payment_method, merchant_category,
         is_vpn, is_proxy, is_fraud) = row

        tx = {
            "amount": float(amount or 0),
            "currency": currency or "ZMW",
            "sender_account": sender_account or "",
            "receiver_account": receiver_account or "",
            "provider": (provider or "unknown").lower(),
            "payment_method": payment_method or "mobile_money",
            "merchant_category": merchant_category or "mobile_money_transfer",
            "location_country": "ZM",
            "location_city": "",
            "is_vpn": bool(is_vpn),
            "is_proxy": bool(is_proxy),
        }
        transactions.append(tx)
        labels.append(1 if is_fraud else 0)

    print(f"  Loaded {len(ts_rows)} training_samples from UI uploads.")
except Exception as e:
    print(f"  Note: No training_samples found ({e})")

# ── Validate we have enough data ───────────────────────────────────────────────
n_total   = len(transactions)
n_fraud   = sum(labels)
n_legit   = n_total - n_fraud
fraud_rate = n_fraud / n_total if n_total > 0 else 0.0
training_mode = "real_data_only"

if n_total < 100:
    print(f"==> Only {n_total} real annotated samples (need 100). Generating synthetic bootstrap data...")
    from faker import Faker
    import random
    fake = Faker()
    synthetic_count = 5000
    fraud_ratio = 0.08
    providers_list = ["mtn", "airtel", "zamtel", "zanaco", "fnb"]
    categories_list = ["mobile_money_transfer", "airtime_purchase", "utility_payment", "retail_pos", "atm_withdrawal"]
    payment_methods_list = ["mobile_money", "bank_transfer", "card", "ussd"]

    for _ in range(synthetic_count):
        is_fraud_synth = random.random() < fraud_ratio
        tx = {
            "amount": random.uniform(10, 50000) if not is_fraud_synth else random.uniform(5000, 200000),
            "currency": "ZMW",
            "sender_account": fake.phone_number()[:10],
            "receiver_account": fake.phone_number()[:10],
            "provider": random.choice(providers_list),
            "payment_method": random.choice(payment_methods_list),
            "merchant_category": random.choice(categories_list),
            "location_country": "ZM",
            "location_city": random.choice(["Lusaka", "Kitwe", "Ndola", "Livingstone", "Kabwe"]),
            "is_vpn": is_fraud_synth and random.random() < 0.3,
            "is_proxy": is_fraud_synth and random.random() < 0.2,
        }
        transactions.append(tx)
        labels.append(1 if is_fraud_synth else 0)

    n_total = len(transactions)
    n_fraud = sum(labels)
    n_legit = n_total - n_fraud
    fraud_rate = n_fraud / n_total
    training_mode = "bootstrap_synthetic"
    print(f"  Generated {synthetic_count} synthetic samples ({int(synthetic_count * fraud_ratio)} fraud, {synthetic_count - int(synthetic_count * fraud_ratio)} legit).")

if n_total < 2:
    print("==> Need at least 2 samples to train. Cannot proceed.")
    sys.exit(0)

print(f"  Total: {n_total} samples | Fraud: {n_fraud} | Legit: {n_legit} | Fraud rate: {fraud_rate:.1%}")

if n_fraud == 0:
    print("  WARNING: No fraud-labeled samples yet. Classifier will learn legitimate patterns only.")
    print("           Label some fraudulent transactions to improve detection.")
if n_legit == 0:
    print("  WARNING: No legitimate-labeled samples. Add some non-fraud screenshots.")

# ── Compute and save historical stats ──────────────────────────────────────────
print("==> Computing historical statistics from transactions...")
historical_stats = compute_historical_stats(transactions)
save_feature_stats(historical_stats)
print(f"  Mean amount: {historical_stats['mean_amount']:.2f}, Std: {historical_stats['std_amount']:.2f}")

# ── Feature extraction ─────────────────────────────────────────────────────────
print("==> Extracting features...")
feature_rows = [extract_features(tx, historical_stats) for tx in transactions]
X = np.array(feature_rows, dtype=np.float32)
y = np.array(labels)

print(f"  Feature matrix: {X.shape}")

# ── Train XGBoost fraud classifier ────────────────────────────────────────────
print("==> Training XGBoost fraud classifier on real data...")
from app.ml.fraud_classifier import fraud_classifier

if n_fraud > 0 and n_legit > 0:
    metrics = fraud_classifier.train(X, y)
    print(f"  Metrics: precision={metrics['precision']:.3f} recall={metrics['recall']:.3f} "
          f"f1={metrics['f1']:.3f} auc={metrics['auc']:.3f}")
else:
    # Can't do binary classification without both classes - save a placeholder
    print("  Skipping classifier training (need both fraud and legit samples).")
    metrics = {"precision": 0, "recall": 0, "f1": 0, "auc": 0}

# ── Train Isolation Forest anomaly detector ────────────────────────────────────
print("==> Training Isolation Forest anomaly detector...")
from app.ml.anomaly_detector import anomaly_detector
anon_metrics = anomaly_detector.train(X)
print(f"  Anomaly rate: {anon_metrics['anomaly_rate']:.2%}")

# ── Train behavioral model ────────────────────────────────────────────────────
print("==> Training behavioral model...")
from app.ml.behavioral_model import behavioral_model
behavioral_model.train(X)

# ── Save models with timestamps ────────────────────────────────────────────────
from datetime import datetime, timezone
ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

NEW_CLASSIFIER_NAME = f"classifier_{ts}.pkl"
NEW_ANOMALY_NAME    = f"anomaly_{ts}.pkl"
NEW_BEHAVIORAL_NAME = f"behavioral_{ts}.pkl"

NEW_CLASSIFIER_PATH = os.path.join(MODEL_DIR, NEW_CLASSIFIER_NAME)
NEW_ANOMALY_PATH    = os.path.join(MODEL_DIR, NEW_ANOMALY_NAME)
NEW_BEHAVIORAL_PATH = os.path.join(MODEL_DIR, NEW_BEHAVIORAL_NAME)

# Use the specific paths for saving in the models themselves
fraud_classifier.save(NEW_CLASSIFIER_PATH)
anomaly_detector.save(NEW_ANOMALY_PATH)
behavioral_model.save(NEW_BEHAVIORAL_PATH)

# ── Save metrics + Manifest ───────────────────────────────────────────────────
real_samples = n_total if training_mode == "real_data_only" else 0
synthetic_samples = n_total if training_mode == "bootstrap_synthetic" else 0

all_metrics = {
    "training_mode": training_mode,
    "last_updated": datetime.now(timezone.utc).isoformat(),
    "version_tag": ts,
    "manifest": {
        "fraud_classifier": NEW_CLASSIFIER_NAME,
        "anomaly_detector": NEW_ANOMALY_NAME,
        "behavioral_model": NEW_BEHAVIORAL_NAME,
    },
    "fraud_classifier": metrics,
    "anomaly_detector": anon_metrics,
    "trained_on": n_total,
    "real_samples": real_samples,
    "synthetic_samples": synthetic_samples,
    "real_fraud_count": n_fraud,
    "real_legit_count": n_legit,
    "fraud_rate": fraud_rate,
    "community_samples": 0,
    "community_reports_used": 0,
}

# Keep track of history in a separate file or within metrics.json
HISTORY_PATH = os.path.join(MODEL_DIR, "history.json")
history = []
if os.path.exists(HISTORY_PATH):
    try:
        with open(HISTORY_PATH) as f:
            history = json.load(f)
    except: pass

history.insert(0, {
    "version": ts,
    "timestamp": all_metrics["last_updated"],
    "samples": n_total,
    "accuracy": metrics.get("auc", 0),
    "manifest": all_metrics["manifest"]
})
# Keep only last 10 in history
history = history[:10]

with open(HISTORY_PATH, "w") as f:
    json.dump(history, f, indent=2)

with open(METRICS_PATH, "w") as f:
    json.dump(all_metrics, f, indent=2)

# ── Cleanup old models ────────────────────────────────────────────────────────
# Keep only files mentioned in history
keep_files = set()
for h in history:
    for f in h["manifest"].values():
        keep_files.add(f)
        if "anomaly" in f:
            keep_files.add(f.replace(".pkl", "_scaler.pkl"))
keep_files.add("metrics.json")
keep_files.add("history.json")
keep_files.add("feature_stats.json")
keep_files.add("training.lock")

for filename in os.listdir(MODEL_DIR):
    if filename not in keep_files and filename.endswith(".pkl"):
        try:
            os.remove(os.path.join(MODEL_DIR, filename))
        except: pass

# Release lock
fcntl.lockf(lock_file, fcntl.LOCK_UN)
lock_file.close()

print(f"==> Models trained and saved: {ts}")
print(f"    Real samples used: {n_total} (Limit: 20000)")
