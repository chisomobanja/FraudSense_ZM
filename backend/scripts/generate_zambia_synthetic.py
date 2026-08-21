"""Generate a reproducible, Zambia-oriented synthetic mobile-money dataset.

The generator uses public fraud typologies as scenario assumptions. It does not
contain, scrape, or claim to reproduce private provider/customer records.

Example:
    python scripts/generate_zambia_synthetic.py --rows 100000 --output-dir data/zambia_synthetic
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path


FIELDS = [
    "transaction_id", "timestamp", "step", "type", "amount", "nameOrig",
    "oldbalanceOrg", "newbalanceOrig", "nameDest", "oldbalanceDest",
    "newbalanceDest", "isFraud", "isFlaggedFraud", "currency", "provider",
    "payment_method", "merchant_category", "location_city",
    "receiver_location_city", "device_fingerprint", "is_vpn", "is_proxy",
    "technique_id", "scenario", "scenario_id", "source_basis", "synthetic",
    "risk_phase", "is_hard_negative", "is_subtle_fraud", "account_age_days",
    "sim_swap_age_hours", "label_status", "outcome_source", "outcome_timestamp",
    "label_confidence",
]

PROVIDERS = ("mtn", "mtn", "mtn", "airtel", "airtel", "airtel", "zamtel")
CITIES = (
    ("Lusaka", 38), ("Kitwe", 11), ("Ndola", 10), ("Livingstone", 6),
    ("Kabwe", 6), ("Chipata", 5), ("Solwezi", 5), ("Mansa", 4),
    ("Kasama", 4), ("Mongu", 3), ("Chingola", 3), ("Other", 5),
)
LEGIT_CATEGORIES = (
    ("mobile_money_transfer", 36), ("airtime_purchase", 17),
    ("utility_payment", 12), ("retail_pos", 12), ("online_payment", 7),
    ("bank_transfer", 5), ("salary_payment", 4), ("loan_repayment", 4),
    ("betting_gambling", 3),
)

# Weights are modelling assumptions, not measured Zambia prevalence.
SCENARIOS = (
    ("impersonation_transfer", "FZ-T040", 18),
    ("account_takeover", "FZ-T001", 14),
    ("fake_loan_upfront_fee", "FZ-T042", 11),
    ("investment_collection", "FZ-T043", 10),
    ("structuring", "FZ-T011", 10),
    ("cash_out", "FZ-T052", 10),
    ("money_mule_ring", "FZ-T031", 9),
    ("velocity_breach", "FZ-T010", 8),
    ("micro_probe", "FZ-T013", 5),
    ("agent_wallet_layering", "FZ-T054", 5),
    ("reversal_scam", "FZ-T040", 8),
)
FRAUD_CLUSTER_SIZE = 6  # aligns with the production 5-in-2-minute velocity rule


def weighted_choice(rng: random.Random, choices):
    return rng.choices([item[0] for item in choices], weights=[item[1] for item in choices], k=1)[0]


def phone(rng: random.Random, index: int) -> str:
    prefix = rng.choice(("095", "096", "097", "075", "076", "077"))
    return f"{prefix}{index % 10_000_000:07d}"


@dataclass
class Wallet:
    account: str
    provider: str
    city: str
    device: str
    balance: float


def make_wallets(rng: random.Random, count: int) -> list[Wallet]:
    wallets = []
    for i in range(count):
        wallets.append(Wallet(
            account=phone(rng, 1_000_000 + i),
            provider=rng.choice(PROVIDERS),
            city=weighted_choice(rng, CITIES),
            device=f"dev_{rng.getrandbits(48):012x}",
            balance=round(max(25.0, rng.lognormvariate(7.2, 1.15)), 2),
        ))
    return wallets


def event_base(ts: datetime, sender: Wallet, receiver: Wallet, amount: float, category: str) -> dict:
    return {
        "timestamp": ts,
        "amount": round(max(0.5, amount), 2),
        "sender": sender,
        "receiver": receiver,
        "merchant_category": category,
        "payment_method": "ussd" if category in {"mobile_money_transfer", "airtime_purchase"} else "app",
        "is_fraud": 0,
        "is_flagged": 0,
        "technique_id": "",
        "scenario": "legitimate",
        "scenario_id": "",
        "is_vpn": 0,
        "is_proxy": 0,
        "is_hard_negative": 0,
        "is_subtle_fraud": 0,
        "account_age_days": 0,
        "sim_swap_age_hours": -1,
    }


def legitimate_event(rng, ts, wallets):
    sender, receiver = rng.sample(wallets, 2)
    category = weighted_choice(rng, LEGIT_CATEGORIES)
    if category == "airtime_purchase":
        amount = rng.choice((5, 10, 20, 50, 100, 200))
    elif category == "utility_payment":
        amount = rng.lognormvariate(5.8, 0.65)
    elif category == "salary_payment":
        amount = rng.lognormvariate(8.3, 0.38)
    else:
        amount = rng.lognormvariate(5.2, 1.0)
    event = event_base(ts, sender, receiver, min(amount, 25_000), category)
    # Hard negatives prevent shortcuts: legitimate users can transact at night,
    # use a VPN, send round/large values, change devices, or move money quickly.
    if rng.random() < 0.16:
        event["is_hard_negative"] = 1
        pattern = rng.choice(("night", "vpn", "round", "large", "new_device"))
        if pattern == "night":
            event["timestamp"] = ts.replace(hour=rng.choice((0, 1, 4, 23)))
        elif pattern == "vpn":
            event["is_vpn"] = 1
            event["is_proxy"] = int(rng.random() < 0.35)
        elif pattern == "round":
            event["amount"] = float(rng.choice((100, 500, 1_000, 2_000, 5_000)))
        elif pattern == "large":
            event["amount"] = rng.uniform(10_001, 25_000)
            event["merchant_category"] = rng.choice(("salary_payment", "bank_transfer", "utility_payment"))
        else:
            event["device_override"] = f"newdev_{rng.getrandbits(48):012x}"
    return event


def fraud_event(rng, ts, wallets, collectors, mules, sequence: int, scenario: str | None = None):
    scenario = scenario or rng.choices(
        [x[0] for x in SCENARIOS], weights=[x[2] for x in SCENARIOS], k=1
    )[0]
    technique = next(x[1] for x in SCENARIOS if x[0] == scenario)
    cluster_index = sequence // FRAUD_CLUSTER_SIZE
    sender = rng.choice(wallets)
    receiver = collectors[cluster_index % len(collectors)]
    category = "mobile_money_transfer"
    amount = rng.lognormvariate(7.1, 0.75)
    vpn = proxy = flagged = 0

    if scenario == "account_takeover":
        amount = rng.uniform(2_000, 18_000)
        receiver = mules[cluster_index % len(mules)]
        vpn = rng.random() < 0.65
        proxy = rng.random() < 0.45
        ts = ts.replace(hour=(0, 1, 2, 3, 4, 23)[cluster_index % 6])
    elif scenario == "fake_loan_upfront_fee":
        amount = rng.choice((150, 250, 350, 500, 750, 1_000))
        category = "loan_repayment"
    elif scenario == "investment_collection":
        amount = rng.choice((500, 1_000, 2_500, 5_000, 10_000))
        category = "online_payment"
    elif scenario == "structuring":
        amount = rng.uniform(850, 4_950)
        receiver = mules[cluster_index % len(mules)]
    elif scenario == "cash_out":
        amount = rng.uniform(2_500, 20_000)
        mule = mules[(sequence // FRAUD_CLUSTER_SIZE) % len(mules)]
        if sequence % FRAUD_CLUSTER_SIZE < FRAUD_CLUSTER_SIZE // 2:
            receiver = mule
            category = "mobile_money_transfer"
        else:
            sender = mule
            receiver = collectors[-1]
            category = "atm_withdrawal"
    elif scenario == "money_mule_ring":
        ring_base = (cluster_index * 3) % len(mules)
        sender = mules[(ring_base + sequence % 3) % len(mules)]
        receiver = mules[(ring_base + (sequence + 1) % 3) % len(mules)]
        amount = rng.uniform(700, 8_000)
    elif scenario == "velocity_breach":
        sender = mules[cluster_index % min(8, len(mules))]
        amount = rng.uniform(50, 1_500)
    elif scenario == "micro_probe":
        amount = rng.uniform(0.5, 4.99)
    elif scenario == "agent_wallet_layering":
        sender = mules[cluster_index % len(mules)]
        receiver = mules[(cluster_index + 3) % len(mules)]
        amount = rng.uniform(1_000, 9_500)
    elif scenario == "impersonation_transfer":
        amount = rng.uniform(300, 7_500)
    elif scenario == "reversal_scam":
        amount = rng.choice((100, 250, 500, 1_000, 2_000, 5_000))
        receiver = collectors[cluster_index % len(collectors)]

    event = event_base(ts, sender, receiver, amount, category)
    event.update({
        "is_fraud": 1,
        "is_flagged": int(flagged or amount >= 15_000),
        "technique_id": technique,
        "scenario": scenario,
        "scenario_id": f"scn_{sequence // FRAUD_CLUSTER_SIZE:08d}",
        "is_vpn": int(vpn),
        "is_proxy": int(proxy),
    })
    if scenario == "account_takeover":
        event["device_override"] = f"newdev_{rng.getrandbits(48):012x}"
        event["sim_swap_age_hours"] = round(rng.uniform(0.25, 72), 2)
    # Subtle positives make part of the fraud population look operationally
    # normal so amount/night/VPN shortcuts cannot solve the dataset alone.
    if rng.random() < 0.32:
        event["is_subtle_fraud"] = 1
        event["is_vpn"] = 0
        event["is_proxy"] = 0
        event["amount"] = round(rng.lognormvariate(5.4, 0.65), 2)
        event.pop("device_override", None)
    return event


def sample_timestamp(rng: random.Random, start: datetime, days: int) -> datetime:
    """Sample realistic daily/pay-cycle activity instead of uniform timestamps."""
    day = rng.randrange(days)
    date = start + timedelta(days=day)
    # Activity peaks around lunch/early evening; a smaller tail remains overnight.
    hour = rng.choices(
        list(range(24)),
        weights=(1,1,1,1,1,2,4,7,9,9,10,12,14,13,12,12,14,17,18,14,9,6,4,2),
        k=1,
    )[0]
    # Payday/month-end traffic receives extra representation.
    if rng.random() < 0.20:
        target_day = rng.choice((24, 25, 26, 27, 28, 1, 2))
        try: date = date.replace(day=target_day)
        except ValueError: pass
    return date.replace(hour=hour, minute=rng.randrange(60), second=rng.randrange(60))


def materialize(events: list[dict], start: datetime) -> list[dict]:
    rows = []
    for index, event in enumerate(sorted(events, key=lambda item: item["timestamp"])):
        sender, receiver = event["sender"], event["receiver"]
        amount = event["amount"]
        old_sender, old_receiver = sender.balance, receiver.balance
        transferred = min(amount, max(sender.balance, amount if event["is_fraud"] else 0.0))
        sender.balance = round(max(0.0, sender.balance - transferred), 2)
        receiver.balance = round(receiver.balance + transferred, 2)
        ts = event["timestamp"]
        category = event["merchant_category"]
        rows.append({
            "transaction_id": f"zmsyn_{index:012d}",
            "timestamp": ts.isoformat().replace("+00:00", "Z"),
            "step": int((ts - start).total_seconds() // 3600) + 1,
            "type": category,
            "amount": f"{amount:.2f}",
            "nameOrig": sender.account,
            "oldbalanceOrg": f"{old_sender:.2f}",
            "newbalanceOrig": f"{sender.balance:.2f}",
            "nameDest": receiver.account,
            "oldbalanceDest": f"{old_receiver:.2f}",
            "newbalanceDest": f"{receiver.balance:.2f}",
            "isFraud": event["is_fraud"],
            "isFlaggedFraud": event["is_flagged"],
            "currency": "ZMW",
            "provider": sender.provider,
            "payment_method": event["payment_method"],
            "merchant_category": category,
            "location_city": sender.city,
            "receiver_location_city": receiver.city,
            "device_fingerprint": event.get("device_override", sender.device),
            "is_vpn": event["is_vpn"],
            "is_proxy": event["is_proxy"],
            "technique_id": event["technique_id"],
            "scenario": event["scenario"],
            "scenario_id": event["scenario_id"],
            "source_basis": "public_typology_assumption_v1",
            "synthetic": 1,
            "risk_phase": "emerging" if ts >= start + timedelta(days=120) else ("seasonal" if ts >= start + timedelta(days=60) else "baseline"),
            "is_hard_negative": event.get("is_hard_negative", 0),
            "is_subtle_fraud": event.get("is_subtle_fraud", 0),
            "account_age_days": event.get("account_age_days") or ((index * 37) % 1_800 + 1),
            "sim_swap_age_hours": event.get("sim_swap_age_hours", -1),
            "label_status": "confirmed" if event["is_fraud"] else "mature_no_dispute",
            "outcome_source": "synthetic_scenario" if event["is_fraud"] else "synthetic_observation_window",
            "outcome_timestamp": (ts + timedelta(days=7 + (index % 38))).isoformat().replace("+00:00", "Z"),
            "label_confidence": "1.0" if event["is_fraud"] else "0.9",
        })
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def generate(rows: int, fraud_rate: float, days: int, seed: int):
    if rows < 100:
        raise ValueError("rows must be at least 100")
    if not 0 < fraud_rate < 0.5:
        raise ValueError("fraud-rate must be between 0 and 0.5")
    rng = random.Random(seed)
    # Keep ordinary graph degree low enough that mule/collector reuse remains
    # discriminative. At 300k rows this produces about 55k fictional wallets.
    wallet_count = max(2_000, min(200_000, int(math.sqrt(rows) * 100)))
    wallets = make_wallets(rng, wallet_count)
    collectors = wallets[-max(12, wallet_count // 200):]
    mules = wallets[-max(40, wallet_count // 80):-len(collectors)]
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    span_seconds = days * 86_400
    fraud_rows = round(rows * fraud_rate)
    events = []
    for _ in range(rows - fraud_rows):
        ts = sample_timestamp(rng, start, days)
        events.append(legitimate_event(rng, ts, wallets))
    cluster_count = math.ceil(fraud_rows / FRAUD_CLUSTER_SIZE)
    cluster_bases = [sample_timestamp(rng, start, days) for _ in range(cluster_count)]
    cluster_scenarios = rng.choices(
        [x[0] for x in SCENARIOS], weights=[x[2] for x in SCENARIOS], k=cluster_count
    )
    for i in range(fraud_rows):
        # Six-event clusters share a short window and exercise the production
        # five-transactions-in-two-minutes velocity rule without using labels.
        cluster = i // FRAUD_CLUSTER_SIZE
        base = cluster_bases[cluster]
        ts = base + timedelta(seconds=(i % FRAUD_CLUSTER_SIZE) * rng.randint(8, 20))
        events.append(fraud_event(
            rng, ts, wallets, collectors, mules, i, scenario=cluster_scenarios[cluster]
        ))
    return materialize(events, start)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=100_000)
    parser.add_argument("--fraud-rate", type=float, default=0.01)
    parser.add_argument("--days", type=int, default=180)
    parser.add_argument("--seed", type=int, default=260)
    parser.add_argument("--output-dir", type=Path, default=Path("data/zambia_synthetic"))
    args = parser.parse_args()

    generated = generate(args.rows, args.fraud_rate, args.days, args.seed)
    train_end = int(len(generated) * 0.70)
    calibration_end = int(len(generated) * 0.85)
    splits = {
        "all": generated,
        "train": generated[:train_end],
        "calibration": generated[train_end:calibration_end],
        "holdout": generated[calibration_end:],
    }
    for name, split_rows in splits.items():
        write_csv(args.output_dir / f"zambia_synthetic_{name}.csv", split_rows)

    scenario_counts = Counter(row["scenario"] for row in generated if row["isFraud"] == 1)
    manifest = {
        "dataset": "FraudSense Zambia Synthetic v1",
        "synthetic": True,
        "public_data_only": True,
        "seed": args.seed,
        "rows": len(generated),
        "fraud_rows": sum(row["isFraud"] for row in generated),
        "fraud_rate": sum(row["isFraud"] for row in generated) / len(generated),
        "period_start": generated[0]["timestamp"],
        "period_end": generated[-1]["timestamp"],
        "chronological_splits": {name: len(value) for name, value in splits.items() if name != "all"},
        "scenario_counts": dict(sorted(scenario_counts.items())),
        "limitations": [
            "Scenario weights are assumptions derived from public typologies, not measured Zambia prevalence.",
            "Synthetic performance cannot validate production precision or authorize automatic blocking.",
            "No private customer, provider, KYC, SIM-swap, dispute, or chargeback data is included.",
        ],
        "realism_controls": {
            "hard_negative_rate": sum(row["is_hard_negative"] for row in generated) / max(1, sum(not row["isFraud"] for row in generated)),
            "subtle_fraud_rate": sum(row["is_subtle_fraud"] for row in generated) / max(1, sum(row["isFraud"] for row in generated)),
            "label_delay_days": "7-44",
            "concept_phases": ["baseline", "seasonal", "emerging"],
        },
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
