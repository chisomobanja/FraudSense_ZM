"""
Train ML models on real transaction data.
Supports CSV files (Colab/standalone) and database (production).

Usage:
  # Database mode (production)
  python train_models.py                        # skip if models exist
  python train_models.py --force                # retrain

  # CSV mode with auto-detection
  python train_models.py --csv data.csv

  # CSV mode with explicit dataset type
  python train_models.py --csv data.csv --dataset-type archive11

  # CSV mode with custom column mapping
  python train_models.py --csv data.csv --column-map '{"amount": "TX_AMOUNT", "is_fraud": "IS_FRAUD"}'

  # Quick test with sample limit
  python train_models.py --csv data.csv --sample 1000
"""
import os
import sys
import json
import argparse
import csv
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.config import settings
from app.ml.feature_engineering import FEATURE_NAMES, extract_features, compute_historical_stats, save_feature_stats
from app.ml.enhanced_classifier import enhanced_classifier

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

# ── Column Mapping Presets ────────────────────────────────────────────────────
# Maps target_field -> source_column_name.
# target_field is consumed by extract_features().
# If source_column_name is None or missing, the field gets a default.

COLUMN_MAP_PRESETS = {
    "basic_tx": {
        "amount": "TX_AMOUNT",
        "sender_account": "SENDER_ACCOUNT_ID",
        "receiver_account": "RECEIVER_ACCOUNT_ID",
        "is_fraud": "IS_FRAUD",
        "timestamp": "TIMESTAMP",
        "merchant_category": "TX_TYPE",
        "currency": None,
        "provider": None,
        "payment_method": None,
        "location_country": None,
        "location_city": None,
        "is_vpn": None,
        "is_proxy": None,
    },
    "archive11": {
        "amount": "amount",
        "sender_account": "account_id",
        "receiver_account": None,
        "is_fraud": "is_fraud",
        "timestamp": "timestamp",
        "merchant_category": "merchant_category",
        "provider": "device_type",
        "payment_method": "card_present",
        "location_country": "merchant_country",
        "location_city": None,
        "is_vpn": None,
        "is_proxy": None,
        "currency": None,
    },
    "synthetic": {
        "amount": "amount",
        "sender_account": "user_id",
        "receiver_account": None,
        "is_fraud": "is_fraud",
        "timestamp": None,
        "merchant_category": "merchant_category",
        "provider": None,
        "payment_method": "transaction_type",
        "location_country": "country",
        "location_city": None,
        "is_vpn": None,
        "is_proxy": None,
        "currency": None,
    },
    "onlinefraud": {
        "amount": "amount",
        "sender_account": "nameOrig",
        "receiver_account": "nameDest",
        "is_fraud": "isFraud",
        "timestamp": None,
        "merchant_category": "type",
        "provider": None,
        "payment_method": None,
        "location_country": None,
        "location_city": None,
        "is_vpn": None,
        "is_proxy": None,
        "currency": None,
    },
    "zambia_synthetic": {
        "amount": "amount",
        "sender_account": "nameOrig",
        "receiver_account": "nameDest",
        "is_fraud": "isFraud",
        "timestamp": "timestamp",
        "merchant_category": "merchant_category",
        "provider": "provider",
        "payment_method": "payment_method",
        "location_country": None,
        "location_city": "location_city",
        "is_vpn": "is_vpn",
        "is_proxy": "is_proxy",
        "currency": "currency",
    },
    "real_seeded_zambia": {
        "amount": "amount",
        "sender_account": "sender_account",
        "receiver_account": "receiver_account",
        "is_fraud": "is_fraud",
        "timestamp": "timestamp",
        "merchant_category": "merchant_category",
        "provider": "provider",
        "payment_method": "payment_method",
        "location_country": "location_country",
        "location_city": "location_city",
        "is_vpn": "is_vpn",
        "is_proxy": "is_proxy",
        "currency": "currency",
    },
    "creditcard": {
        "amount": "Amount",
        "is_fraud": "Class",
        "timestamp": "Time",
        "sender_account": None,
        "receiver_account": None,
        "merchant_category": None,
        "provider": None,
        "payment_method": None,
        "location_country": None,
        "location_city": None,
        "is_vpn": None,
        "is_proxy": None,
        "currency": None,
    },
}

DATASET_SIGNATURES = {
    "basic_tx": {"TX_AMOUNT", "SENDER_ACCOUNT_ID", "IS_FRAUD"},
    "archive11": {"account_id", "merchant_category", "mcc_code", "card_present", "is_fraud"},
    "synthetic": {"user_id", "transaction_type", "device_risk_score", "is_fraud"},
    "onlinefraud": {"nameOrig", "nameDest", "oldbalanceOrg", "newbalanceDest", "isFraud"},
    "zambia_synthetic": {"transaction_id", "technique_id", "scenario", "synthetic", "isFraud"},
    "real_seeded_zambia": {"row_id", "technique_id", "scenario", "synthetic", "is_fraud", "sender_account", "receiver_account"},
    "creditcard": {"V1", "Amount", "Class"},
}

VALID_TARGET_FIELDS = {
    "amount", "currency", "sender_account", "receiver_account",
    "provider", "payment_method", "merchant_category",
    "location_country", "location_city", "is_vpn", "is_proxy",
    "is_fraud", "timestamp",
}


def detect_dataset_type(columns: list) -> str | None:
    """Auto-detect dataset type by matching column names against known signatures."""
    col_set = {c.lower() for c in columns}
    best_match = None
    best_score = 0
    for dtype, sig in DATASET_SIGNATURES.items():
        score = sum(1 for s in sig if s.lower() in col_set)
        if score > best_score:
            best_score = score
            best_match = dtype
    return best_match if best_score >= 2 else None


def parse_column_map(json_str: str) -> dict:
    """Parse a JSON column mapping string and validate target fields."""
    try:
        mapping = json.loads(json_str)
    except json.JSONDecodeError as e:
        print(f"  ERROR: Invalid JSON in --column-map: {e}")
        sys.exit(1)
    for key in mapping:
        if key not in VALID_TARGET_FIELDS:
            print(f"  WARNING: Unknown target field '{key}' in column map (ignored)")
    return mapping


def read_csv_with_mapping(csv_path: str, column_map: dict, sample_limit: int = None) -> tuple:
    """
    Read a CSV file and map columns according to column_map.
    Returns (transactions, labels).
    """
    transactions = []
    labels = []

    with open(csv_path, newline="") as f:
        reader = csv.DictReader(f)
        source_columns = reader.fieldnames or []

        source_to_target = {}
        for target_field, source_col in column_map.items():
            if target_field == "is_fraud":
                continue
            if source_col is not None and source_col in source_columns:
                source_to_target[source_col] = target_field

        fraud_col = column_map.get("is_fraud")
        has_fraud_col = fraud_col is not None and fraud_col in source_columns

        print(f"  Source columns: {source_columns}")
        print(f"  Applied mapping: {source_to_target}")
        if has_fraud_col:
            print(f"  Fraud label column: {fraud_col}")

        for i, row in enumerate(reader):
            if sample_limit is not None and i >= sample_limit:
                break

            tx = {
                "amount": 0.0,
                "currency": "ZMW",
                "sender_account": "",
                "receiver_account": "",
                "provider": "unknown",
                "payment_method": "mobile_money",
                "merchant_category": "mobile_money_transfer",
                "location_country": "ZM",
                "location_city": "",
                "is_vpn": False,
                "is_proxy": False,
            }

            for source_col, target_field in source_to_target.items():
                val = row.get(source_col, "")
                if target_field == "amount":
                    tx["amount"] = float(val) if val else 0.0
                elif target_field == "currency":
                    tx["currency"] = val or "ZMW"
                elif target_field == "sender_account":
                    tx["sender_account"] = val or ""
                elif target_field == "receiver_account":
                    tx["receiver_account"] = val or ""
                elif target_field == "provider":
                    tx["provider"] = (val or "unknown").lower()
                elif target_field == "payment_method":
                    if isinstance(val, str) and val in ("0", "1"):
                        tx["payment_method"] = "card" if val == "1" else "mobile_money"
                    else:
                        tx["payment_method"] = (val or "mobile_money").lower()
                elif target_field == "merchant_category":
                    tx["merchant_category"] = (val or "mobile_money_transfer").lower().replace(" ", "_")
                elif target_field == "location_country":
                    tx["location_country"] = val or "ZM"
                elif target_field == "location_city":
                    tx["location_city"] = val or ""
                elif target_field == "is_vpn":
                    tx["is_vpn"] = bool(int(val)) if val else False
                elif target_field == "is_proxy":
                    tx["is_proxy"] = bool(int(val)) if val else False
                elif target_field == "timestamp":
                    tx["timestamp"] = val

            transactions.append(tx)

            if has_fraud_col:
                raw = row.get(fraud_col, "0")
                if isinstance(raw, str):
                    labels.append(1 if raw.lower() in ("true", "1", "yes") else 0)
                else:
                    labels.append(1 if raw else 0)
            else:
                labels.append(0)

    return transactions, labels


# ── Argument parsing ──────────────────────────────────────────────────────────
parser = argparse.ArgumentParser()
parser.add_argument("--csv", type=str, default=None, help="Path to CSV file")
parser.add_argument("--graph-csv", type=str, default=None,
                    help="Optional separate CSV used to build graph models")
parser.add_argument("--calibration-csv", type=str, default=None,
                    help="Natural-prevalence CSV used to tune the classifier threshold")
parser.add_argument("--max-alerts-per-10000", type=float, default=50.0,
                    help="Maximum classifier alerts per 10,000 calibration transactions")
parser.add_argument("--min-calibration-precision", type=float, default=0.10,
                    help="Minimum preferred precision when selecting the deployed threshold")
parser.add_argument("--threshold-policy", choices=["operational", "recall"],
                    default="operational",
                    help="Operational alert-budget policy or legacy recall-first calibration")
parser.add_argument("--target-recall", type=float, default=0.80,
                    help="Target recall used by the legacy recall-first policy")
parser.add_argument("--dataset-type", type=str, default="auto",
                    choices=["auto", "basic_tx", "archive11", "synthetic", "onlinefraud", "zambia_synthetic", "real_seeded_zambia", "creditcard", "custom"],
                    help="Preset dataset format")
parser.add_argument("--column-map", type=str, default=None,
                    help='JSON string mapping source columns to target: {"amount": "TX_AMOUNT", ...}')
parser.add_argument("--force", action="store_true", help="Retrain even if models exist")
parser.add_argument("--sample", type=int, default=None, help="Limit to N rows for quick testing")
args = parser.parse_args()
if not 0 < args.max_alerts_per_10000 <= 10000:
    parser.error("--max-alerts-per-10000 must be between 0 and 10000")
if not 0 <= args.min_calibration_precision <= 1:
    parser.error("--min-calibration-precision must be between 0 and 1")
if not 0 < args.target_recall <= 1:
    parser.error("--target-recall must be between 0 and 1")

ALL_EXIST = all(os.path.exists(p) for p in [CLASSIFIER_PATH, ANOMALY_PATH, BEHAVIORAL_PATH])
if ALL_EXIST and not args.force:
    print("==> All ML models already trained. Skipping. (use --force to retrain)")
    fcntl.lockf(lock_file, fcntl.LOCK_UN)
    sys.exit(0)

transactions = []
labels = []
training_mode = "csv_input" if args.csv else "database"
input_is_synthetic = False

# ── Load from CSV file ────────────────────────────────────────────────────────
if args.csv:
    print(f"==> Loading transaction data from CSV: {args.csv}")
    if not os.path.exists(args.csv):
        print(f"  ERROR: CSV file not found: {args.csv}")
        sys.exit(1)

    with open(args.csv, newline="") as f:
        reader = csv.DictReader(f)
        source_columns = reader.fieldnames or []

    print(f"  Detected columns: {source_columns}")
    input_is_synthetic = (
        args.dataset_type in {"synthetic", "zambia_synthetic"}
        or "synthetic" in {column.lower() for column in source_columns}
    )

    column_map = None
    if args.column_map:
        column_map = parse_column_map(args.column_map)
        print(f"  Using custom column map from --column-map")
    elif args.dataset_type and args.dataset_type != "auto" and args.dataset_type != "custom":
        column_map = COLUMN_MAP_PRESETS.get(args.dataset_type)
        print(f"  Using preset column map: {args.dataset_type}")
    elif args.dataset_type == "auto":
        detected = detect_dataset_type(source_columns)
        if detected:
            column_map = COLUMN_MAP_PRESETS[detected]
            print(f"  Auto-detected dataset type: {detected}")
        else:
            print("  Could not auto-detect dataset type. Trying best-effort mapping...")

    if column_map is None:
        column_map = {"is_fraud": "is_fraud" if "is_fraud" in source_columns else None}
        for col in source_columns:
            cl = col.lower()
            if cl in ("amount", "tx_amount", "transaction_amount", "value"):
                column_map["amount"] = col
            elif cl in ("sender", "sender_account", "sender_id", "user_id", "account_id", "nameorig"):
                column_map.setdefault("sender_account", col)
            elif cl in ("receiver", "receiver_account", "receiver_id", "namedest"):
                column_map.setdefault("receiver_account", col)
            elif cl in ("timestamp", "time", "date", "transaction_date"):
                column_map.setdefault("timestamp", col)
            elif cl in ("merchant_category", "category", "tx_type", "type", "transaction_type"):
                column_map.setdefault("merchant_category", col)
        print(f"  Using best-effort column map: {column_map}")

    transactions, labels = read_csv_with_mapping(args.csv, column_map, args.sample)

    print(f"  Loaded {len(transactions)} transactions from CSV.")
    if len(transactions) == 0:
        print("  ERROR: CSV file is empty or has no matching columns.")
        sys.exit(1)

# ── Load real annotated samples from database ─────────────────────────────────
else:
    print("==> Loading real annotated screenshots from database...")

    import psycopg2

    db_url = settings.DATABASE_SYNC_URL
    try:
        conn = psycopg2.connect(db_url)
        cur = conn.cursor()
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
        sys.exit(1)

# ── Also load from UI-uploaded training_samples (DB mode only) ────────────────
if not args.csv:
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

# ── Validate we have enough data ──────────────────────────────────────────────
n_total   = len(transactions)
n_fraud   = sum(labels)
n_legit   = n_total - n_fraud
fraud_rate = n_fraud / n_total if n_total > 0 else 0.0
training_mode = (
    "synthetic_csv" if args.csv and input_is_synthetic
    else "csv_input" if args.csv
    else "real_data_only"
)

if n_total < 100 and not args.csv:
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
    if not args.csv:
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

# ── Compute and save historical stats ─────────────────────────────────────────
print("==> Computing historical statistics from transactions...")
historical_stats = compute_historical_stats(transactions)
save_feature_stats(historical_stats)
print(f"  Mean amount: {historical_stats['mean_amount']:.2f}, Std: {historical_stats['std_amount']:.2f}")

# ── Feature extraction ────────────────────────────────────────────────────────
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
    print("  Skipping classifier training (need both fraud and legit samples).")
    metrics = {"precision": 0, "recall": 0, "f1": 0, "auc": 0}

# Tune the deployed threshold on a separate, natural-prevalence time window.
if args.calibration_csv and fraud_classifier.model is not None:
    from sklearn.metrics import precision_recall_curve

    print(f"==> Calibrating decision threshold from {args.calibration_csv}...")
    calibration_transactions, calibration_labels = read_csv_with_mapping(
        args.calibration_csv, column_map, None
    )
    calibration_y = np.asarray(calibration_labels, dtype=np.int8)
    if len(np.unique(calibration_y)) < 2:
        raise ValueError("Calibration dataset must contain both fraud and legitimate rows")
    calibration_X = np.asarray([
        extract_features(tx, historical_stats) for tx in calibration_transactions
    ], dtype=np.float32)
    calibration_prob = fraud_classifier.model.predict_proba(calibration_X)[:, 1]
    precision, recall, thresholds = precision_recall_curve(calibration_y, calibration_prob)
    curve_precision = precision[:-1]
    curve_recall = recall[:-1]
    positives = int(calibration_y.sum())
    predicted_positive = np.divide(
        curve_recall * positives,
        curve_precision,
        out=np.full_like(curve_precision, np.inf, dtype=float),
        where=curve_precision > 0,
    )
    alerts_per_10000 = predicted_positive / len(calibration_y) * 10000.0

    policy_fallback = False
    if args.threshold_policy == "recall":
        recall_candidates = np.flatnonzero(curve_recall >= args.target_recall)
        if not len(recall_candidates):
            raise ValueError("No classifier threshold satisfies the target recall")
        best = recall_candidates[np.argmax(curve_precision[recall_candidates])]
    else:
        within_budget = alerts_per_10000 <= args.max_alerts_per_10000
        preferred = np.flatnonzero(
            within_budget & (curve_precision >= args.min_calibration_precision)
        )
        if len(preferred):
            # Maximize recall; use precision as the tie-breaker.
            order = np.lexsort((curve_precision[preferred], curve_recall[preferred]))
            best = preferred[order[-1]]
        else:
            budget_candidates = np.flatnonzero(within_budget)
            if not len(budget_candidates):
                raise ValueError("No classifier threshold satisfies the configured alert budget")
            policy_fallback = True
            f1 = np.divide(
                2 * curve_precision * curve_recall,
                curve_precision + curve_recall,
                out=np.zeros_like(curve_precision),
                where=(curve_precision + curve_recall) > 0,
            )
            best = budget_candidates[np.argmax(f1[budget_candidates])]

    fraud_classifier.decision_threshold = float(thresholds[best])
    metrics["decision_threshold"] = fraud_classifier.decision_threshold
    metrics["calibration_precision"] = float(curve_precision[best])
    metrics["calibration_recall"] = float(curve_recall[best])
    metrics["calibration_alerts_per_10000"] = float(alerts_per_10000[best])
    metrics["calibration_samples"] = int(len(calibration_y))
    metrics["calibration_fraud_rate"] = float(calibration_y.mean())
    metrics["threshold_policy"] = {
        "name": args.threshold_policy,
        "max_alerts_per_10000": float(args.max_alerts_per_10000),
        "min_precision": float(args.min_calibration_precision),
        "target_recall": float(args.target_recall),
        "fallback_used": policy_fallback,
    }
    print(f"  Threshold={fraud_classifier.decision_threshold:.6f}, "
          f"precision={curve_precision[best]:.3f}, recall={curve_recall[best]:.3f}, "
          f"alerts/10K={alerts_per_10000[best]:.1f}")

# ── Train Isolation Forest anomaly detector ───────────────────────────────────
print("==> Training Isolation Forest anomaly detector...")
from app.ml.anomaly_detector import anomaly_detector
anon_metrics = anomaly_detector.train(X)
print(f"  Anomaly rate: {anon_metrics['anomaly_rate']:.2%}")

# ── Train behavioral model ────────────────────────────────────────────────────
print("==> Training behavioral model...")
from app.ml.behavioral_model import behavioral_model
behavioral_model.train(X)

# ── Train autoencoder detector ────────────────────────────────────────────────
print("==> Training autoencoder anomaly detector...")
from app.ml.autoencoder_detector import autoencoder_detector
autoencoder_metrics = autoencoder_detector.train(X)
print(f"  Autoencoder threshold={autoencoder_metrics['threshold']:.4f}, anomaly_rate={autoencoder_metrics['anomaly_rate']:.2%}")

# ── Train enhanced classifier sub-models ──────────────────────────────────────
print("==> Training enhanced classifier (Random Forest, LightGBM, Neural Network)...")
if n_fraud > 0 and n_legit > 0:
    rf_metrics = enhanced_classifier.train_random_forest(X, y)
    if rf_metrics:
        print(f"  Random Forest: auc={rf_metrics.get('auc', 0):.3f}")
    lgb_metrics = enhanced_classifier.train_lightgbm(X, y)
    if lgb_metrics:
        print(f"  LightGBM: auc={lgb_metrics.get('auc', 0):.3f}")
    nn_metrics = enhanced_classifier.train_neural_network(X, y)
    if nn_metrics:
        print(f"  Neural Network: auc={nn_metrics.get('auc', 0):.3f}")
    enhanced_classifier.is_loaded = True
else:
    print("  Skipping enhanced sub-models (need both fraud and legit samples).")
    rf_metrics = lgb_metrics = nn_metrics = {}

# ── Rebuild graph analyzers from transaction data ─────────────────────────────
print("==> Rebuilding graph analyzers from transaction data...")
from app.ml.graph_analyzer import graph_analyzer
from app.ml.advanced_graph_analyzer import advanced_graph_analyzer
from app.ml.knowledge_graph import knowledge_graph

graph_analyzer.graph.clear()
advanced_graph_analyzer.graph.clear()

from app.ml.knowledge_graph import KnowledgeGraph
fresh_knowledge_graph = KnowledgeGraph()

graph_transactions = transactions
graph_labels = labels
if args.graph_csv:
    print(f"  Loading separate graph dataset: {args.graph_csv}")
    graph_transactions, graph_labels = read_csv_with_mapping(
        args.graph_csv, column_map, None
    )

for i, tx in enumerate(graph_transactions):
    sender = tx.get("sender_account", f"sender_{i}")
    receiver = tx.get("receiver_account", f"receiver_{i}")
    amount = float(tx.get("amount", 0))
    tx_id = f"tx_train_{i}"

    graph_analyzer.add_transaction(sender, receiver, amount, tx_id)
    advanced_graph_analyzer.add_relationship(sender, receiver, weight=min(amount / 1000, 10), relationship_type="transaction")

    fresh_knowledge_graph.add_node(sender, "account", label=sender[:12], risk_score=0.5 if graph_labels[i] else 0.0)
    fresh_knowledge_graph.add_node(receiver, "account", label=receiver[:12], risk_score=0.5 if graph_labels[i] else 0.0)
    fresh_knowledge_graph.add_edge(sender, receiver, "transferred_to", weight=min(amount / 1000, 10))

graph_analyzer.save()
advanced_graph_analyzer.run_louvain_community_detection()
advanced_graph_analyzer.save()
fresh_knowledge_graph.save()

import app.ml.knowledge_graph as kg_mod
kg_mod.knowledge_graph = fresh_knowledge_graph
knowledge_graph = fresh_knowledge_graph
print(f"  Graph: {graph_analyzer.graph.number_of_nodes()} nodes, {graph_analyzer.graph.number_of_edges()} edges")
print(f"  Advanced: {advanced_graph_analyzer.graph.number_of_nodes()} nodes, {len(set(advanced_graph_analyzer.communities.values()))} communities")
print(f"  Knowledge Graph: {len(knowledge_graph.nodes)} nodes, {len(knowledge_graph.edges)} edges")

# ── Save models with timestamps ───────────────────────────────────────────────
from datetime import datetime, timezone
ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

NEW_CLASSIFIER_NAME  = f"classifier_{ts}.pkl"
NEW_ANOMALY_NAME     = f"anomaly_{ts}.pkl"
NEW_BEHAVIORAL_NAME  = f"behavioral_{ts}.pkl"

NEW_CLASSIFIER_PATH  = os.path.join(MODEL_DIR, NEW_CLASSIFIER_NAME)
NEW_ANOMALY_PATH     = os.path.join(MODEL_DIR, NEW_ANOMALY_NAME)
NEW_BEHAVIORAL_PATH  = os.path.join(MODEL_DIR, NEW_BEHAVIORAL_NAME)

fraud_classifier.save(NEW_CLASSIFIER_PATH)
anomaly_detector.save(NEW_ANOMALY_PATH)
behavioral_model.save(NEW_BEHAVIORAL_PATH)

# ── Save canonical symlinks (point to latest) ─────────────────────────────────
import shutil
shutil.copy2(NEW_CLASSIFIER_PATH, CLASSIFIER_PATH)
shutil.copy2(NEW_ANOMALY_PATH, ANOMALY_PATH)
shutil.copy2(NEW_BEHAVIORAL_PATH, BEHAVIORAL_PATH)
canonical_scaler_src = NEW_ANOMALY_PATH.replace(".pkl", "_scaler.pkl")
canonical_scaler_dst = os.path.join(MODEL_DIR, "anomaly_scaler.pkl")
if not os.path.isfile(canonical_scaler_src):
    raise FileNotFoundError(f"Timestamped anomaly scaler was not created: {canonical_scaler_src}")
shutil.copy2(canonical_scaler_src, canonical_scaler_dst)

# ── Save metrics + Manifest ───────────────────────────────────────────────────
is_synthetic_training = training_mode in {"bootstrap_synthetic", "synthetic_csv"}
real_samples = 0 if is_synthetic_training else n_total
synthetic_samples = n_total if is_synthetic_training else 0

manifest = {
    "fraud_classifier": NEW_CLASSIFIER_NAME,
    "anomaly_detector": NEW_ANOMALY_NAME,
    "anomaly_scaler": NEW_ANOMALY_NAME.replace(".pkl", "_scaler.pkl"),
    "behavioral_model": NEW_BEHAVIORAL_NAME,
    "random_forest": "random_forest.pkl",
    "lightgbm": "lightgbm_classifier.pkl",
    "neural_network_keras": "neural_network.keras",
    "neural_network_mlp": "neural_network_mlp.pkl",
    "neural_network_scaler": "neural_network_scaler.pkl",
    "autoencoder": "autoencoder.pkl",
    "autoencoder_scaler": "autoencoder_scaler.pkl",
    "fraud_graph": "fraud_graph.pkl",
    "advanced_graph": "advanced_graph.pkl",
    "knowledge_graph": "knowledge_graph.pkl",
}
# TensorFlow and sklearn neural implementations are alternatives. Only advertise
# an optional artifact when this run actually produced it.
manifest = {
    key: filename for key, filename in manifest.items()
    if os.path.isfile(os.path.join(MODEL_DIR, filename))
    or key in {"fraud_classifier", "anomaly_detector", "anomaly_scaler", "behavioral_model"}
}

all_metrics = {
    "training_mode": training_mode,
    "last_updated": datetime.now(timezone.utc).isoformat(),
    "version_tag": ts,
    "manifest": manifest,
    "feature_contract": {
        "feature_count": int(X.shape[1]),
        "feature_names": list(FEATURE_NAMES),
    },
    "fraud_classifier": metrics,
    "anomaly_detector": anon_metrics,
    "autoencoder": autoencoder_metrics,
    "random_forest": {k: float(v) for k, v in rf_metrics.items()} if rf_metrics else {},
    "lightgbm": {k: float(v) for k, v in lgb_metrics.items()} if lgb_metrics else {},
    "neural_network": {k: float(v) for k, v in nn_metrics.items()} if nn_metrics else {},
    "graph_analyzer": {
        "nodes": graph_analyzer.graph.number_of_nodes(),
        "edges": graph_analyzer.graph.number_of_edges(),
    },
    "advanced_graph_analyzer": {
        "nodes": advanced_graph_analyzer.graph.number_of_nodes(),
        "edges": advanced_graph_analyzer.graph.number_of_edges(),
        "communities": len(set(advanced_graph_analyzer.communities.values())),
    },
    "knowledge_graph": {
        "nodes": len(knowledge_graph.nodes),
        "edges": len(knowledge_graph.edges),
    },
    "trained_on": n_total,
    "real_samples": real_samples,
    "synthetic_samples": synthetic_samples,
    "real_fraud_count": 0 if is_synthetic_training else n_fraud,
    "real_legit_count": 0 if is_synthetic_training else n_legit,
    "synthetic_fraud_count": n_fraud if is_synthetic_training else 0,
    "synthetic_legit_count": n_legit if is_synthetic_training else 0,
    "fraud_rate": fraud_rate,
    "community_samples": 0,
    "community_reports_used": 0,
}

HISTORY_PATH = os.path.join(MODEL_DIR, "history.json")
history = []
if os.path.exists(HISTORY_PATH):
    try:
        with open(HISTORY_PATH) as f:
            history = json.load(f)
    except Exception:
        pass

history.insert(0, {
    "version": ts,
    "timestamp": all_metrics["last_updated"],
    "samples": n_total,
    "accuracy": metrics.get("auc", 0),
    "manifest": all_metrics["manifest"]
})
history = history[:10]

# Record hashes for every manifest artifact that was actually produced. Optional
# TensorFlow/sklearn alternatives may legitimately be absent.
import hashlib

def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

all_metrics["checksums"] = {
    filename: file_sha256(os.path.join(MODEL_DIR, filename))
    for filename in set(all_metrics["manifest"].values())
    if os.path.isfile(os.path.join(MODEL_DIR, filename))
}

with open(HISTORY_PATH, "w") as f:
    json.dump(history, f, indent=2)

with open(METRICS_PATH, "w") as f:
    json.dump(all_metrics, f, indent=2)

# ── Cleanup old models ────────────────────────────────────────────────────────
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

# Canonical and auxiliary artifacts are loaded directly by production modules,
# rather than through the timestamped manifest entries.
keep_files.update([
    os.path.basename(CLASSIFIER_PATH),
    os.path.basename(ANOMALY_PATH),
    "anomaly_scaler.pkl",
    os.path.basename(BEHAVIORAL_PATH),
    "random_forest.pkl",
    "lightgbm_classifier.pkl",
    "neural_network.keras",
    "neural_network_mlp.pkl",
    "neural_network_scaler.pkl",
    "autoencoder.pkl",
    "autoencoder_scaler.pkl",
    "fraud_graph.pkl",
    "advanced_graph.pkl",
    "knowledge_graph.pkl",
    "node_embeddings.npy",
    "drift_baseline.json",
    "ab_test_config.json",
    "ensemble_weights.json",
])

for filename in os.listdir(MODEL_DIR):
    if filename not in keep_files and filename.endswith(".pkl"):
        try:
            os.remove(os.path.join(MODEL_DIR, filename))
        except Exception:
            pass

# Release lock
fcntl.lockf(lock_file, fcntl.LOCK_UN)
lock_file.close()

print(f"==> Models trained and saved: {ts}")
print(f"    Real samples used: {n_total}")
