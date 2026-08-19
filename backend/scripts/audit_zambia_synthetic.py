"""Strict quality and leakage audit for FraudSense Zambia synthetic CSVs."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path


MODEL_INPUT_COLUMNS = {
    "amount", "nameOrig", "nameDest", "timestamp", "merchant_category",
    "provider", "payment_method", "is_vpn", "is_proxy", "device_fingerprint",
}
FORBIDDEN_MODEL_INPUTS = {
    "isFraud", "isFlaggedFraud", "technique_id", "scenario", "scenario_id",
    "label_status", "outcome_source", "outcome_timestamp", "label_confidence",
    "is_hard_negative", "is_subtle_fraud", "synthetic",
}


def audit(path: Path) -> dict:
    total = fraud = hard_negative = subtle = 0
    ids = set()
    scenarios = Counter()
    phases = Counter()
    first_ts = last_ts = previous_ts = None
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        columns = set(reader.fieldnames or [])
        required = MODEL_INPUT_COLUMNS | FORBIDDEN_MODEL_INPUTS | {"transaction_id", "currency"}
        missing = required - columns
        if missing:
            raise ValueError(f"missing columns: {sorted(missing)}")
        if MODEL_INPUT_COLUMNS & FORBIDDEN_MODEL_INPUTS:
            raise AssertionError("model input contract includes leakage columns")
        for row in reader:
            total += 1
            txid = row["transaction_id"]
            if txid in ids: raise ValueError(f"duplicate transaction_id: {txid}")
            ids.add(txid)
            ts = row["timestamp"]
            if previous_ts and ts < previous_ts: raise ValueError("rows are not chronological")
            first_ts = first_ts or ts; last_ts = previous_ts = ts
            is_fraud = row["isFraud"] == "1"
            fraud += is_fraud
            hard_negative += (not is_fraud and row["is_hard_negative"] == "1")
            subtle += (is_fraud and row["is_subtle_fraud"] == "1")
            if is_fraud:
                if not row["technique_id"].startswith("FZ-T"): raise ValueError("fraud row missing technique")
                scenarios[row["scenario"]] += 1
            phases[row["risk_phase"]] += 1
    if total < 100: raise ValueError("dataset too small")
    if fraud == 0 or total == fraud: raise ValueError("both classes are required")
    hard_rate = hard_negative / (total - fraud)
    subtle_rate = subtle / fraud
    if hard_rate < 0.10: raise ValueError(f"hard-negative rate too low: {hard_rate:.2%}")
    if subtle_rate < 0.20: raise ValueError(f"subtle-fraud rate too low: {subtle_rate:.2%}")
    if len(scenarios) < 8: raise ValueError(f"scenario coverage too low: {len(scenarios)}")
    if set(phases) != {"baseline", "seasonal", "emerging"}: raise ValueError(f"missing concept phases: {phases}")
    return {
        "rows": total, "fraud": fraud, "fraud_rate": fraud / total,
        "hard_negative_rate": hard_rate, "subtle_fraud_rate": subtle_rate,
        "scenario_counts": dict(sorted(scenarios.items())), "phase_counts": dict(phases),
        "period_start": first_ts, "period_end": last_ts,
        "leakage_columns_excluded_from_model_inputs": sorted(FORBIDDEN_MODEL_INPUTS),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--json-output", type=Path)
    args = parser.parse_args()
    report = audit(args.csv)
    rendered = json.dumps(report, indent=2)
    print(rendered)
    if args.json_output:
        args.json_output.write_text(rendered, encoding="utf-8")


if __name__ == "__main__":
    main()
