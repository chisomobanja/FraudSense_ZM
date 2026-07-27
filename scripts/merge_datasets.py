"""
Merge 3 transaction datasets into one unified CSV for FraudSense training.

Aims to produce columns the model actually uses:
  amount, sender_account, receiver_account, merchant_category,
  timestamp, is_fraud, payment_method, provider, location_country,
  currency, is_vpn, is_proxy

Unavailable fields get safe defaults.
"""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, "..", "Datasets(1)", "Datasets")

OUTPUT = os.path.join(HERE, "..", "merged_training_data.csv")

FIELDS = [
    "amount", "sender_account", "receiver_account", "merchant_category",
    "timestamp", "is_fraud", "payment_method", "provider",
    "location_country", "currency", "is_vpn", "is_proxy",
]


def parse_bool(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return bool(v)
    s = str(v).strip().lower()
    return s in ("true", "1", "yes", "t")


def parse_amount(v):
    try:
        s = str(v).replace("$", "").replace(",", "").strip()
        return float(s) if s else 0.0
    except (ValueError, TypeError):
        return 0.0


def read_archive11():
    """archive(11)/transactions.csv — feature-rich"""
    rows = []
    path = os.path.join(BASE, "archive(11)", "transactions.csv")
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append({
                "amount": parse_amount(r.get("amount", 0)),
                "sender_account": r.get("account_id", ""),
                "receiver_account": "",
                "merchant_category": (r.get("merchant_category", "") or "mobile_money_transfer").lower().replace(" ", "_"),
                "timestamp": r.get("timestamp", ""),
                "is_fraud": 1 if parse_bool(r.get("is_fraud", 0)) else 0,
                "payment_method": "card" if r.get("card_present") == "1" else ("mobile_money" if r.get("card_present") == "0" else "mobile_money"),
                "provider": (r.get("device_type", "") or "unknown").lower(),
                "location_country": r.get("merchant_country", "") or "ZM",
                "currency": "ZMW",
                "is_vpn": False,
                "is_proxy": False,
            })
    print(f"  archive(11)/transactions.csv → {len(rows)} rows")
    return rows


def read_basic_tx():
    """Datasets/transactions.csv — direct FraudSense format"""
    rows = []
    path = os.path.join(BASE, "transactions.csv")
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append({
                "amount": parse_amount(r.get("TX_AMOUNT", 0)),
                "sender_account": r.get("SENDER_ACCOUNT_ID", ""),
                "receiver_account": r.get("RECEIVER_ACCOUNT_ID", ""),
                "merchant_category": (r.get("TX_TYPE", "") or "mobile_money_transfer").lower().replace(" ", "_"),
                "timestamp": r.get("TIMESTAMP", ""),
                "is_fraud": 1 if parse_bool(r.get("IS_FRAUD", 0)) else 0,
                "payment_method": "mobile_money",
                "provider": "unknown",
                "location_country": "ZM",
                "currency": "ZMW",
                "is_vpn": False,
                "is_proxy": False,
            })
    print(f"  Datasets/transactions.csv → {len(rows)} rows")
    return rows


def read_synthetic():
    """archive(13)/synthetic_fraud_dataset.csv — synthetic labeled"""
    rows = []
    path = os.path.join(BASE, "archive(13)", "synthetic_fraud_dataset.csv")
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append({
                "amount": parse_amount(r.get("amount", 0)),
                "sender_account": r.get("user_id", ""),
                "receiver_account": "",
                "merchant_category": (r.get("merchant_category", "") or "mobile_money_transfer").lower().replace(" ", "_"),
                "timestamp": "",
                "is_fraud": 1 if parse_bool(r.get("is_fraud", 0)) else 0,
                "payment_method": (r.get("transaction_type", "") or "mobile_money").lower(),
                "provider": "unknown",
                "location_country": r.get("country", "") or "ZM",
                "currency": "ZMW",
                "is_vpn": False,
                "is_proxy": False,
            })
    print(f"  archive(13)/synthetic_fraud_dataset.csv → {len(rows)} rows")
    return rows


def main():
    print("Merging datasets...\n")

    all_rows = []
    all_rows.extend(read_archive11())
    all_rows.extend(read_basic_tx())
    all_rows.extend(read_synthetic())

    print(f"\nTotal: {len(all_rows)} rows")

    fraud_count = sum(1 for r in all_rows if r["is_fraud"])
    legit_count = len(all_rows) - fraud_count
    print(f"Fraud: {fraud_count} | Legit: {legit_count} | Rate: {fraud_count/len(all_rows)*100:.2f}%")

    with open(OUTPUT, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(all_rows)

    print(f"\nSaved: {OUTPUT} ({os.path.getsize(OUTPUT) / 1024 / 1024:.1f} MB)")


if __name__ == "__main__":
    main()
