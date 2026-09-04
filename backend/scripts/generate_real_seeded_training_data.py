"""Generate a full-matrix Zambia fraud training dataset.

The generator combines:
1. Full FraudSense technique coverage across the known FZ-TXXX matrix.
2. Public Zambia scam archetypes curated in a local seed library.
3. Verified community scam reports from the FraudSense database when available.

Important:
- This can cover the full known FraudSense technique catalog.
- It cannot prove coverage of every real scam behavior in Zambia.
- Gap techniques that depend on provider/carrier telemetry are represented as
  proxy simulations and marked clearly in the manifest and row metadata.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import re
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any


SEED_LIBRARY = Path(__file__).resolve().parent.parent / "data" / "zambia_public_scam_seeds.json"
DEFAULT_OUTPUT = Path("data/real_seeded_training/fraudsense_full_matrix_training.csv")
PREFIXES = ["095", "096", "097", "075", "076", "077"]
PROVIDERS = ["mtn", "airtel", "zamtel"]
LEGIT_PROVIDERS = ["mtn", "airtel", "zamtel", "zanaco", "fnb", "absa", "stanbic"]
ZAMBIA_CITIES = ["Lusaka", "Kitwe", "Ndola", "Livingstone", "Kabwe", "Chipata", "Kasama", "Solwezi", "Mansa", "Mongu"]
REGIONAL_CITIES = ["Harare", "Gaborone", "Lilongwe", "Johannesburg", "Dar es Salaam", "Nairobi"]
COUNTRY_BY_CITY = {
    "Lusaka": "ZM",
    "Kitwe": "ZM",
    "Ndola": "ZM",
    "Livingstone": "ZM",
    "Kabwe": "ZM",
    "Chipata": "ZM",
    "Kasama": "ZM",
    "Solwezi": "ZM",
    "Mansa": "ZM",
    "Mongu": "ZM",
    "Harare": "ZW",
    "Gaborone": "BW",
    "Lilongwe": "MW",
    "Johannesburg": "ZA",
    "Dar es Salaam": "TZ",
    "Nairobi": "KE",
}
LEGIT_CATEGORIES = [
    ("mobile_money_transfer", 34),
    ("airtime_topup", 16),
    ("bill_payment", 12),
    ("retail_payment", 10),
    ("salary_payment", 6),
    ("government_payment", 5),
    ("loan_repayment", 6),
    ("betting", 4),
    ("utility_payment", 4),
    ("bank_transfer", 3),
]
PAYMENT_METHOD_BY_CATEGORY = {
    "mobile_money_transfer": "ussd",
    "airtime_topup": "ussd",
    "loan_repayment": "app",
    "online_payment": "app",
    "retail_payment": "app",
    "bill_payment": "app",
    "utility_payment": "app",
    "salary_payment": "bank_transfer",
    "government_payment": "app",
    "betting": "app",
    "atm_withdrawal": "card",
    "bank_transfer": "bank_transfer",
    "crypto_exchange": "app",
}
COMMUNITY_CATEGORY_TO_TECHNIQUE = {
    "impersonation": "FZ-T040",
    "loan_fraud": "FZ-T042",
    "investment_scam": "FZ-T043",
    "phishing": "FZ-T041",
    "mobile_money_fraud": "FZ-T010",
    "other": "FZ-T040",
}


@dataclass(frozen=True)
class TechniqueSpec:
    technique_id: str
    technique_name: str
    category: str
    scenario: str
    observability: str
    merchant_category: str
    amount_min_zmw: float
    amount_max_zmw: float
    description: str
    default_weight: float = 1.0


@dataclass
class ScamSeed:
    seed_id: str
    category: str
    technique_id: str
    technique_name: str
    scenario: str
    title: str
    summary: str
    source_name: str
    source_url: str
    source_date: str
    amount_min_zmw: float
    amount_max_zmw: float
    provenance_type: str
    observability: str
    merchant_category: str
    signals: list[str] = field(default_factory=list)
    channels: list[str] = field(default_factory=list)
    phone_number: str = ""
    report_count: int = 0
    weight: float = 1.0


@dataclass
class Wallet:
    account: str
    provider: str
    city: str
    country: str
    account_age_days: int
    device_fingerprint: str
    risk_band: str


TECHNIQUE_SPECS: list[TechniqueSpec] = [
    TechniqueSpec("FZ-T001", "Account Takeover (ATO)", "identity_account", "account_takeover", "direct", "mobile_money_transfer", 500, 18000, "Unauthorized access followed by wallet draining.", 1.6),
    TechniqueSpec("FZ-T002", "Synthetic Identity", "identity_account", "synthetic_identity", "proxy", "mobile_money_transfer", 200, 9500, "Fabricated identity used to open and abuse accounts.", 1.2),
    TechniqueSpec("FZ-T003", "Device Spoofing", "identity_account", "device_spoofing", "proxy", "mobile_money_transfer", 150, 8000, "Shared or manipulated device identity across many accounts.", 1.1),
    TechniqueSpec("FZ-T004", "SIM Swap", "identity_account", "sim_swap", "proxy", "mobile_money_transfer", 500, 18000, "Post-channel-change takeover approximated with available fields.", 1.3),
    TechniqueSpec("FZ-T005", "New Account Fraud", "identity_account", "new_account_fraud", "direct", "mobile_money_transfer", 300, 12000, "Fresh account used for rapid suspicious activity.", 1.3),
    TechniqueSpec("FZ-T010", "Velocity Breach", "transaction_abuse", "velocity_breach", "direct", "mobile_money_transfer", 50, 1500, "Short-window transaction bursts.", 1.4),
    TechniqueSpec("FZ-T011", "Structuring / Smurfing", "transaction_abuse", "structuring", "direct", "mobile_money_transfer", 850, 4950, "Large value split under thresholds.", 1.3),
    TechniqueSpec("FZ-T012", "Round Amount Laundering", "transaction_abuse", "round_amount_laundering", "direct", "mobile_money_transfer", 100, 5000, "Repeated round-value movement.", 0.8),
    TechniqueSpec("FZ-T013", "Micro-transaction Probe", "transaction_abuse", "micro_probe", "direct", "mobile_money_transfer", 0.5, 4.99, "Small probes before escalation.", 1.0),
    TechniqueSpec("FZ-T014", "Large Value Extraction", "transaction_abuse", "large_value_extraction", "direct", "mobile_money_transfer", 10001, 50000, "High-value payout event.", 1.1),
    TechniqueSpec("FZ-T020", "VPN / Proxy Routing", "obfuscation", "vpn_proxy_routing", "direct", "mobile_money_transfer", 100, 12000, "Traffic masked behind VPN/proxy indicators.", 1.1),
    TechniqueSpec("FZ-T021", "Off-Hours Operation", "obfuscation", "off_hours_operation", "direct", "mobile_money_transfer", 100, 8000, "Night-time suspicious activity.", 1.0),
    TechniqueSpec("FZ-T022", "Geographic Anomaly", "obfuscation", "geographic_anomaly", "proxy", "mobile_money_transfer", 100, 12000, "Unusual city/country for account history.", 1.0),
    TechniqueSpec("FZ-T023", "Account Hopping", "obfuscation", "account_hopping", "direct", "mobile_money_transfer", 300, 7000, "Sequential same-prefix account cycling.", 1.0),
    TechniqueSpec("FZ-T024", "Impossible Travel", "obfuscation", "impossible_travel", "proxy", "mobile_money_transfer", 100, 10000, "Successive distant transactions too close in time.", 1.0),
    TechniqueSpec("FZ-T030", "Fraud Ring Detection", "collusion_networks", "fraud_ring", "proxy", "mobile_money_transfer", 500, 9000, "Dense coordinated transaction cluster.", 1.2),
    TechniqueSpec("FZ-T031", "Money Mule Network", "collusion_networks", "money_mule", "proxy", "mobile_money_transfer", 700, 8000, "Pass-through mule flows with low retention.", 1.3),
    TechniqueSpec("FZ-T032", "Fan-Out Collection", "collusion_networks", "fan_out_collection", "proxy", "mobile_money_transfer", 100, 3000, "Many senders into one collector.", 1.2),
    TechniqueSpec("FZ-T033", "Layered Transactions", "collusion_networks", "layered_transactions", "proxy", "mobile_money_transfer", 300, 8500, "Multi-hop laundering chain.", 1.1),
    TechniqueSpec("FZ-T034", "Flagged Neighbor Proximity", "collusion_networks", "flagged_neighbor_proximity", "proxy", "mobile_money_transfer", 250, 4500, "Account transacting with multiple risky neighbors.", 0.9),
    TechniqueSpec("FZ-T035", "Merchant Collusion", "collusion_networks", "merchant_collusion", "proxy", "retail_payment", 800, 15000, "Merchant linked to flagged entities and odd volume.", 1.1),
    TechniqueSpec("FZ-T040", "Impersonation Scam", "social_engineering", "impersonation_transfer", "seeded", "mobile_money_transfer", 100, 7500, "Trusted identity spoofing convinces victim to transfer.", 1.4),
    TechniqueSpec("FZ-T041", "Phishing Campaign", "social_engineering", "phishing_campaign", "seeded", "mobile_money_transfer", 250, 12000, "Credential theft or malicious-link induced transfer.", 1.3),
    TechniqueSpec("FZ-T042", "Fake Loan Scam", "social_engineering", "fake_loan_upfront_fee", "seeded", "loan_repayment", 150, 1000, "Advance-fee fake loan collections.", 1.3),
    TechniqueSpec("FZ-T043", "Investment / Ponzi Scheme", "social_engineering", "investment_collection", "seeded", "online_payment", 500, 10000, "Guaranteed-return collection wallets.", 1.2),
    TechniqueSpec("FZ-T050", "High-Risk Merchant Abuse", "platform_abuse", "high_risk_merchant_abuse", "direct", "betting", 150, 6000, "Fraud routed via risky merchant categories.", 1.0),
    TechniqueSpec("FZ-T051", "Cross-Provider Arbitrage", "platform_abuse", "cross_provider_arbitrage", "proxy", "mobile_money_transfer", 200, 8000, "Provider chain exploits limit/settlement differences.", 1.0),
    TechniqueSpec("FZ-T052", "Cash-Out Pattern", "platform_abuse", "cash_out", "proxy", "atm_withdrawal", 500, 20000, "Inbound then immediate ATM withdrawal.", 1.1),
    TechniqueSpec("FZ-T053", "Temporal Pattern Matching", "platform_abuse", "temporal_pattern", "proxy", "mobile_money_transfer", 250, 4000, "Same amount and hour recurring at intervals.", 1.0),
    TechniqueSpec("FZ-T054", "Agent Wallet Layering", "platform_abuse", "agent_wallet_layering", "proxy", "mobile_money_transfer", 800, 10000, "Funds routed through agent-like intermediaries.", 1.0),
    TechniqueSpec("FZ-T055", "Bulk SIM Account Fabrication", "platform_abuse", "bulk_sim_fabrication", "proxy", "mobile_money_transfer", 100, 5000, "Mass low-age account cluster standing in for SIM registration abuse.", 0.9),
    TechniqueSpec("FZ-T056", "USSD Channel Exploitation", "platform_abuse", "ussd_exploitation", "proxy", "mobile_money_transfer", 50, 2500, "USSD-heavy burst pattern approximated from transaction channel.", 0.9),
    TechniqueSpec("FZ-T057", "Cross-Border Mobile Money Abuse", "platform_abuse", "cross_border_abuse", "proxy", "mobile_money_transfer", 300, 12000, "Cross-border corridor movement approximated via geo fields.", 0.9),
]


def _spec_by_id() -> dict[str, TechniqueSpec]:
    return {spec.technique_id: spec for spec in TECHNIQUE_SPECS}


def _weighted_choice(rng: random.Random, pairs: list[tuple[str, int]]) -> str:
    return rng.choices([k for k, _ in pairs], weights=[v for _, v in pairs], k=1)[0]


def _phone(rng: random.Random, prefix: str | None = None) -> str:
    use_prefix = prefix or rng.choice(PREFIXES)
    return f"+260{use_prefix[1:]}{rng.randint(1000000, 9999999)}"


def _device(rng: random.Random, family: str = "dev") -> str:
    return f"{family}_{rng.getrandbits(44):011x}"


def _canonical_phone(number: str | None) -> str:
    if not number:
        return ""
    digits = re.sub(r"\D", "", number)
    if digits.startswith("260") and len(digits) == 12:
        return f"+{digits}"
    if digits.startswith("0") and len(digits) == 10:
        return f"+260{digits[1:]}"
    if len(digits) == 9:
        return f"+260{digits}"
    return number.strip()


def _database_url() -> str:
    explicit = os.environ.get("DATABASE_SYNC_URL") or os.environ.get("DATABASE_URL")
    if explicit:
        return explicit
    return "sqlite:///backend/fraudsense_dev.db"


def _sync_database_url(url: str) -> str:
    if url.startswith("sqlite+aiosqlite:///"):
        return url.replace("sqlite+aiosqlite:///", "sqlite:///", 1)
    if url.startswith("postgresql+asyncpg://"):
        return url.replace("postgresql+asyncpg://", "postgresql+psycopg2://", 1)
    return url


def _build_catalog_seeds() -> list[ScamSeed]:
    return [
        ScamSeed(
            seed_id=f"catalog-{spec.technique_id.lower()}",
            category=spec.category,
            technique_id=spec.technique_id,
            technique_name=spec.technique_name,
            scenario=spec.scenario,
            title=spec.technique_name,
            summary=spec.description,
            source_name="FraudSense Technique Catalog",
            source_url="local://fraudsense/technique-catalog",
            source_date=date.today().isoformat(),
            amount_min_zmw=spec.amount_min_zmw,
            amount_max_zmw=spec.amount_max_zmw,
            provenance_type="catalog_full_matrix",
            observability=spec.observability,
            merchant_category=spec.merchant_category,
            signals=[spec.technique_id.lower(), spec.scenario],
            channels=[],
            weight=spec.default_weight,
        )
        for spec in TECHNIQUE_SPECS
    ]


def _load_public_seeds(path: Path) -> list[ScamSeed]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    spec_lookup = _spec_by_id()
    seeds: list[ScamSeed] = []
    for item in raw:
        spec = spec_lookup[item["technique_id"]]
        seeds.append(
            ScamSeed(
                seed_id=item["seed_id"],
                category=item["category"],
                technique_id=item["technique_id"],
                technique_name=spec.technique_name,
                scenario=item["scenario"],
                title=item["title"],
                summary=item["summary"],
                source_name=item["source_name"],
                source_url=item["source_url"],
                source_date=item["source_date"],
                amount_min_zmw=float(item["amount_min_zmw"]),
                amount_max_zmw=float(item["amount_max_zmw"]),
                provenance_type="public_seed_library",
                observability=spec.observability,
                merchant_category=spec.merchant_category,
                signals=list(item.get("signals", [])),
                channels=list(item.get("channels", [])),
                weight=max(1.0, spec.default_weight + 0.2),
            )
        )
    return seeds


def _fetch_verified_report_rows(db_url: str, limit: int) -> list[dict[str, Any]]:
    sql = """
        SELECT
            phone_number,
            category,
            description,
            upvotes,
            created_at
        FROM scam_reports
        WHERE status = 'verified'
        ORDER BY upvotes DESC, created_at DESC
        LIMIT ?
    """
    if db_url.startswith("sqlite:///"):
        sqlite_path = db_url.replace("sqlite:///", "", 1)
        conn = sqlite3.connect(sqlite_path)
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(sql, (limit,)).fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()
    try:
        from sqlalchemy import create_engine, text
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "SQLAlchemy is required for non-SQLite verified report loading. "
            "Install backend dependencies or run with --no-verified-reports."
        ) from exc
    engine = create_engine(db_url)
    with engine.connect() as conn:
        rows = conn.execute(text(sql.replace("?", ":limit")), {"limit": limit}).mappings().all()
    return [dict(row) for row in rows]


def _load_verified_report_seeds(limit: int) -> tuple[list[ScamSeed], dict[str, Any]]:
    db_url = _sync_database_url(_database_url())
    spec_lookup = _spec_by_id()
    try:
        rows = _fetch_verified_report_rows(db_url, limit)
        seeds: list[ScamSeed] = []
        for index, row in enumerate(rows, start=1):
            category = str(row["category"] or "other")
            technique_id = COMMUNITY_CATEGORY_TO_TECHNIQUE.get(category, "FZ-T040")
            spec = spec_lookup[technique_id]
            description = (row["description"] or "").strip()
            summary = description[:220] if description else f"Verified Zambia scam report for {spec.technique_name}."
            upvotes = int(row["upvotes"] or 0)
            created_at = row["created_at"]
            source_date = created_at.date().isoformat() if hasattr(created_at, "date") else date.today().isoformat()
            phone_number = _canonical_phone(row["phone_number"])
            channels = ["phone_call", "sms", "whatsapp"]
            if technique_id == "FZ-T041":
                channels = ["sms", "whatsapp", "fake_link"]
            elif technique_id == "FZ-T042":
                channels = ["facebook", "sms", "whatsapp"]
            elif technique_id == "FZ-T043":
                channels = ["whatsapp", "telegram", "facebook"]
            seeds.append(
                ScamSeed(
                    seed_id=f"community-{index:04d}",
                    category=category,
                    technique_id=technique_id,
                    technique_name=spec.technique_name,
                    scenario=spec.scenario,
                    title=f"Verified community report: {category.replace('_', ' ')}",
                    summary=summary,
                    source_name="FraudSense Community Intel",
                    source_url="app://community/reports",
                    source_date=source_date,
                    amount_min_zmw=spec.amount_min_zmw,
                    amount_max_zmw=spec.amount_max_zmw,
                    provenance_type="verified_community_report",
                    observability=spec.observability,
                    merchant_category=spec.merchant_category,
                    phone_number=phone_number,
                    report_count=max(1, upvotes + 1),
                    signals=["verified_report", spec.scenario, technique_id.lower()],
                    channels=channels,
                    weight=spec.default_weight + 1.0 + min(4.0, upvotes * 0.35),
                )
            )
        return seeds, {"database_url": db_url, "loaded_verified_reports": len(seeds)}
    except Exception as exc:
        return [], {"database_url": db_url, "loaded_verified_reports": 0, "warning": str(exc)}


def _make_wallets(rng: random.Random, count: int, providers: list[str], risk_band: str, regional: bool = False) -> list[Wallet]:
    wallets: list[Wallet] = []
    city_pool = ZAMBIA_CITIES + REGIONAL_CITIES if regional else ZAMBIA_CITIES
    for _ in range(count):
        city = rng.choice(city_pool)
        wallets.append(
            Wallet(
                account=_phone(rng),
                provider=rng.choice(providers),
                city=city,
                country=COUNTRY_BY_CITY[city],
                account_age_days=rng.randint(2, 1800) if risk_band == "legit" else rng.randint(1, 420),
                device_fingerprint=_device(rng, "dev"),
                risk_band=risk_band,
            )
        )
    return wallets


def _payment_method(category: str) -> str:
    return PAYMENT_METHOD_BY_CATEGORY.get(category, "app")


def _sample_legit_amount(rng: random.Random, category: str) -> float:
    if category == "airtime_topup":
        return float(rng.choice([5, 10, 20, 50, 100, 200]))
    if category == "salary_payment":
        return round(rng.uniform(1800, 18000), 2)
    if category in {"government_payment", "bill_payment", "utility_payment"}:
        return round(rng.uniform(25, 2500), 2)
    if category in {"betting", "retail_payment"}:
        return round(rng.uniform(20, 2500), 2)
    return round(rng.uniform(5, 6000), 2)


def _sample_timestamp(rng: random.Random, start: datetime, days: int, off_hours: bool = False) -> datetime:
    day = rng.randrange(days)
    dt = start + timedelta(days=day)
    hour_pool = (
        [0, 1, 2, 3, 4, 5, 22, 23] if off_hours
        else rng.choices(list(range(24)), weights=[1, 1, 1, 1, 1, 2, 4, 6, 8, 9, 10, 12, 13, 12, 11, 12, 14, 16, 17, 14, 10, 7, 4, 2], k=24)
    )
    hour = rng.choice(hour_pool) if off_hours else rng.choice(hour_pool)
    if rng.random() < 0.18:
        target_day = rng.choice([1, 2, 24, 25, 26, 27, 28])
        try:
            dt = dt.replace(day=target_day)
        except ValueError:
            pass
    return dt.replace(hour=hour, minute=rng.randrange(60), second=rng.randrange(60))


def _sample_amount(rng: random.Random, seed: ScamSeed, round_bias: bool = False) -> float:
    if seed.scenario == "micro_probe":
        return round(rng.uniform(0.5, 4.99), 2)
    if seed.scenario in {"fake_loan_upfront_fee", "round_amount_laundering"}:
        values = [100, 150, 250, 350, 500, 750, 1000, 2500, 5000]
        return float(rng.choice(values if seed.scenario == "fake_loan_upfront_fee" else [100, 500, 1000, 2000, 3000, 5000]))
    if seed.scenario == "investment_collection":
        return float(rng.choice([500, 1000, 2500, 5000, 10000]))
    amount = round(rng.uniform(seed.amount_min_zmw, seed.amount_max_zmw), 2)
    if round_bias:
        return float(int(amount / 100) * 100 or 100)
    return amount


def _row_base(row_id: str, timestamp: datetime, sender: Wallet, receiver: Wallet, amount: float, merchant_category: str) -> dict[str, str]:
    return {
        "row_id": row_id,
        "timestamp": timestamp.isoformat().replace("+00:00", "Z"),
        "amount": f"{amount:.2f}",
        "currency": "ZMW",
        "sender_account": sender.account,
        "receiver_account": receiver.account,
        "provider": sender.provider,
        "payment_method": _payment_method(merchant_category),
        "merchant_category": merchant_category,
        "location_city": sender.city,
        "location_country": sender.country,
        "receiver_location_city": receiver.city,
        "receiver_location_country": receiver.country,
        "account_age_days": str(sender.account_age_days),
        "device_fingerprint": sender.device_fingerprint,
        "sim_swap_age_hours": "-1",
    }


def _legit_row(rng: random.Random, wallets: list[Wallet], timestamp: datetime, row_id: str) -> dict[str, str]:
    sender, receiver = rng.sample(wallets, 2)
    category = _weighted_choice(rng, LEGIT_CATEGORIES)
    amount = _sample_legit_amount(rng, category)
    hard_negative = rng.random() < 0.18
    is_vpn = hard_negative and rng.random() < 0.12
    is_proxy = is_vpn and rng.random() < 0.25
    if hard_negative and rng.random() < 0.30:
        amount = float(rng.choice([100, 500, 1000, 2500, 5000, 10000]))
    row = _row_base(row_id, timestamp, sender, receiver, amount, category)
    row.update(
        {
            "is_vpn": str(bool(is_vpn)).lower(),
            "is_proxy": str(bool(is_proxy)).lower(),
            "is_fraud": "false",
            "technique_id": "",
            "technique_name": "",
            "technique_ids": "",
            "scenario": "legitimate",
            "scenario_id": "",
            "seed_id": "",
            "seed_title": "",
            "seed_category": "",
            "seed_origin": "behavioral_negative",
            "seed_provenance_type": "synthetic_background",
            "source_basis": "synthetic_legitimate_background",
            "description_fragment": "Benign Zambia-oriented mobile money activity.",
            "seed_phone_number": "",
            "seed_report_count": "0",
            "seed_signal_tags": "",
            "seed_channels": "",
            "label_confidence": "0.90",
            "synthetic": "true",
            "is_hard_negative": str(int(hard_negative)),
            "is_subtle_fraud": "0",
            "cluster_size": "1",
            "coverage_mode": "background",
            "observability": "direct",
        }
    )
    return row


def _clone_wallet(wallet: Wallet, **updates: Any) -> Wallet:
    payload = {
        "account": wallet.account,
        "provider": wallet.provider,
        "city": wallet.city,
        "country": wallet.country,
        "account_age_days": wallet.account_age_days,
        "device_fingerprint": wallet.device_fingerprint,
        "risk_band": wallet.risk_band,
    }
    payload.update(updates)
    return Wallet(**payload)


def _cluster_size_for(rng: random.Random, seed: ScamSeed) -> int:
    mapping = {
        "velocity_breach": (5, 8),
        "fraud_ring": (4, 7),
        "money_mule": (4, 7),
        "fan_out_collection": (5, 10),
        "layered_transactions": (4, 6),
        "temporal_pattern": (4, 8),
        "agent_wallet_layering": (4, 7),
        "cash_out": (3, 5),
        "sim_swap": (3, 4),
        "phishing_campaign": (3, 5),
        "account_takeover": (3, 5),
    }
    low, high = mapping.get(seed.scenario, (2, 4))
    return rng.randint(low, high)


def _fraud_cluster(
    rng: random.Random,
    seed: ScamSeed,
    cluster_id: int,
    victims: list[Wallet],
    collectors: list[Wallet],
    mules: list[Wallet],
    merchants: list[Wallet],
    base_ts: datetime,
    start_index: int,
) -> list[dict[str, str]]:
    cluster_size = _cluster_size_for(rng, seed)
    rows: list[dict[str, str]] = []
    sender_base = rng.choice(victims)
    receiver_base = rng.choice(collectors)
    merchant_base = rng.choice(merchants)
    mule_base = rng.choice(mules)
    round_bias = seed.scenario == "round_amount_laundering"

    for offset in range(cluster_size):
        ts = base_ts + timedelta(minutes=offset * rng.randint(1, 45), seconds=rng.randint(0, 50))
        sender = sender_base
        receiver = receiver_base
        merchant_category = seed.merchant_category
        amount = _sample_amount(rng, seed, round_bias=round_bias)
        is_vpn = False
        is_proxy = False
        subtle = 0
        sim_swap_age_hours = -1.0
        device = sender.device_fingerprint
        technique_ids = [seed.technique_id]

        if seed.scenario in {"account_takeover", "phishing_campaign"}:
            receiver = rng.choice(mules)
            is_vpn = rng.random() < 0.55
            is_proxy = rng.random() < 0.35
            device = _device(rng, "newdev")
            if seed.scenario == "account_takeover":
                technique_ids.append("FZ-T001")
            if seed.scenario == "phishing_campaign":
                technique_ids.extend(["FZ-T041", "FZ-T001"])
            if rng.random() < 0.25:
                subtle = 1
                is_vpn = False
                is_proxy = False
                amount = round(rng.uniform(300, 2500), 2)
        elif seed.scenario == "sim_swap":
            receiver = rng.choice(mules)
            is_vpn = rng.random() < 0.40
            is_proxy = rng.random() < 0.20
            sim_swap_age_hours = round(rng.uniform(0.25, 36), 2)
            device = _device(rng, "swapdev")
        elif seed.scenario == "synthetic_identity":
            sender = _clone_wallet(sender_base, account_age_days=rng.randint(1, 14), device_fingerprint=_device(rng, "syn"))
            receiver = rng.choice(collectors)
        elif seed.scenario == "device_spoofing":
            sender = _clone_wallet(rng.choice(victims), device_fingerprint="shared_dev_cluster_001")
            receiver = rng.choice(collectors)
        elif seed.scenario == "new_account_fraud":
            sender = _clone_wallet(sender_base, account_age_days=rng.randint(1, 2), device_fingerprint=_device(rng, "newacct"))
            receiver = rng.choice(collectors)
        elif seed.scenario == "velocity_breach":
            sender = mule_base
            receiver = rng.choice(collectors)
        elif seed.scenario == "structuring":
            sender = rng.choice(victims)
            receiver = rng.choice(collectors)
            amount = round(rng.uniform(850, 4950), 2)
        elif seed.scenario == "large_value_extraction":
            sender = rng.choice(victims)
            receiver = rng.choice(mules)
        elif seed.scenario == "vpn_proxy_routing":
            is_vpn = True
            is_proxy = rng.random() < 0.60
        elif seed.scenario == "off_hours_operation":
            ts = ts.replace(hour=rng.choice([23, 0, 1, 2, 3, 4, 5]))
        elif seed.scenario == "geographic_anomaly":
            sender = _clone_wallet(sender_base, city=rng.choice(ZAMBIA_CITIES), country="ZM")
            receiver = _clone_wallet(receiver_base, city=rng.choice(REGIONAL_CITIES), country=COUNTRY_BY_CITY[rng.choice(REGIONAL_CITIES)])
        elif seed.scenario == "account_hopping":
            prefix = rng.choice(PREFIXES)
            sender = _clone_wallet(sender_base, account=_phone(rng, prefix=prefix))
            receiver = _clone_wallet(receiver_base, account=_phone(rng, prefix=prefix))
        elif seed.scenario == "impossible_travel":
            city_a = rng.choice(ZAMBIA_CITIES)
            city_b = rng.choice([city for city in REGIONAL_CITIES if COUNTRY_BY_CITY[city] != COUNTRY_BY_CITY[city_a]])
            sender = _clone_wallet(sender_base, city=city_a, country=COUNTRY_BY_CITY[city_a])
            if offset > 0:
                sender = _clone_wallet(sender, city=city_b, country=COUNTRY_BY_CITY[city_b])
                ts = base_ts + timedelta(minutes=offset * rng.randint(5, 20))
        elif seed.scenario == "fraud_ring":
            sender = rng.choice(mules)
            receiver = rng.choice(mules)
        elif seed.scenario == "money_mule":
            sender = rng.choice(victims)
            receiver = mule_base if offset % 2 == 0 else rng.choice(collectors)
        elif seed.scenario == "fan_out_collection":
            sender = rng.choice(victims)
            receiver = receiver_base if not seed.phone_number else _clone_wallet(receiver_base, account=seed.phone_number)
            amount = round(rng.uniform(100, 3000), 2)
        elif seed.scenario == "layered_transactions":
            chain = [rng.choice(victims), rng.choice(mules), rng.choice(mules), rng.choice(collectors)]
            sender = chain[min(offset, len(chain) - 2)]
            receiver = chain[min(offset + 1, len(chain) - 1)]
        elif seed.scenario == "flagged_neighbor_proximity":
            sender = rng.choice(mules)
            receiver = rng.choice(collectors)
        elif seed.scenario == "merchant_collusion":
            receiver = merchant_base
            merchant_category = "retail_payment"
            amount = round(rng.uniform(800, 15000), 2)
        elif seed.scenario == "impersonation_transfer":
            sender = rng.choice(victims)
            receiver = receiver_base if not seed.phone_number else _clone_wallet(receiver_base, account=seed.phone_number)
        elif seed.scenario == "fake_loan_upfront_fee":
            sender = rng.choice(victims)
            receiver = receiver_base if not seed.phone_number else _clone_wallet(receiver_base, account=seed.phone_number)
        elif seed.scenario == "investment_collection":
            sender = rng.choice(victims)
            receiver = receiver_base if not seed.phone_number else _clone_wallet(receiver_base, account=seed.phone_number)
            amount = float(rng.choice([500, 1000, 2500, 5000, 10000]))
        elif seed.scenario == "high_risk_merchant_abuse":
            receiver = merchant_base
            merchant_category = rng.choice(["betting", "crypto_exchange"])
        elif seed.scenario == "cross_provider_arbitrage":
            sender = _clone_wallet(sender_base, provider=rng.choice(PROVIDERS))
            receiver = _clone_wallet(receiver_base, provider=rng.choice([p for p in PROVIDERS if p != sender.provider]))
        elif seed.scenario == "cash_out":
            if offset == 0:
                sender = rng.choice(victims)
                receiver = mule_base
                merchant_category = "mobile_money_transfer"
            else:
                sender = mule_base
                receiver = _clone_wallet(receiver_base, city=rng.choice(ZAMBIA_CITIES), country="ZM")
                merchant_category = "atm_withdrawal"
                amount = float(rng.choice([500, 1000, 2000, 5000, 10000]))
        elif seed.scenario == "temporal_pattern":
            amount = float(rng.choice([250, 500, 1000, 1500, 2000]))
            ts = base_ts.replace(hour=base_ts.hour, minute=(base_ts.minute // 5) * 5, second=0) + timedelta(days=offset if offset < 3 else 0)
        elif seed.scenario == "agent_wallet_layering":
            sender = mule_base
            receiver = _clone_wallet(rng.choice(collectors), provider=rng.choice(PROVIDERS))
        elif seed.scenario == "bulk_sim_fabrication":
            sender = _clone_wallet(
                sender_base,
                account=_phone(rng, prefix="097"),
                account_age_days=rng.randint(1, 5),
                device_fingerprint="bulk_sim_device_001",
            )
            receiver = rng.choice(collectors)
        elif seed.scenario == "ussd_exploitation":
            merchant_category = "mobile_money_transfer"
            amount = round(rng.uniform(50, 2500), 2)
            ts = base_ts + timedelta(seconds=offset * rng.randint(10, 25))
        elif seed.scenario == "cross_border_abuse":
            regional_city = rng.choice(REGIONAL_CITIES)
            receiver = _clone_wallet(receiver_base, city=regional_city, country=COUNTRY_BY_CITY[regional_city])
            is_vpn = rng.random() < 0.35

        row = _row_base(
            row_id=f"real_seeded_{start_index + offset:08d}",
            timestamp=ts,
            sender=sender,
            receiver=receiver,
            amount=amount,
            merchant_category=merchant_category,
        )
        row["device_fingerprint"] = device
        row.update(
            {
                "is_vpn": str(bool(is_vpn)).lower(),
                "is_proxy": str(bool(is_proxy)).lower(),
                "is_fraud": "true",
                "technique_id": seed.technique_id,
                "technique_name": seed.technique_name,
                "technique_ids": ",".join(dict.fromkeys(technique_ids)),
                "scenario": seed.scenario,
                "scenario_id": f"cluster_{cluster_id:07d}",
                "seed_id": seed.seed_id,
                "seed_title": seed.title,
                "seed_category": seed.category,
                "seed_origin": seed.provenance_type,
                "seed_provenance_type": seed.provenance_type,
                "source_basis": f"{seed.source_name} | {seed.source_date} | {seed.source_url}",
                "description_fragment": seed.summary,
                "seed_phone_number": seed.phone_number,
                "seed_report_count": str(seed.report_count),
                "seed_signal_tags": ",".join(seed.signals),
                "seed_channels": ",".join(seed.channels),
                "label_confidence": "0.97" if seed.provenance_type == "verified_community_report" else "0.94",
                "synthetic": "true",
                "is_hard_negative": "0",
                "is_subtle_fraud": str(subtle),
                "cluster_size": str(cluster_size),
                "coverage_mode": "proxy" if seed.observability == "proxy" else ("seeded" if seed.observability == "seeded" else "direct"),
                "observability": seed.observability,
                "sim_swap_age_hours": f"{sim_swap_age_hours:.2f}" if sim_swap_age_hours >= 0 else "-1",
            }
        )
        rows.append(row)
    return rows


def _allocate_minimum_coverage(fraud_target: int) -> dict[str, int]:
    technique_count = len(TECHNIQUE_SPECS)
    minimum_rows = technique_count * 2
    if fraud_target < minimum_rows:
        raise ValueError(
            f"fraud rows ({fraud_target}) are too few for full-matrix coverage. "
            f"Need at least {minimum_rows} fraud rows to cover {technique_count} techniques."
        )
    allocation = {spec.technique_id: 2 for spec in TECHNIQUE_SPECS}
    remainder = fraud_target - minimum_rows
    total_weight = sum(spec.default_weight for spec in TECHNIQUE_SPECS)
    for spec in TECHNIQUE_SPECS:
        extra = int(remainder * (spec.default_weight / total_weight))
        allocation[spec.technique_id] += extra
    assigned = sum(allocation.values())
    specs = sorted(TECHNIQUE_SPECS, key=lambda item: item.default_weight, reverse=True)
    idx = 0
    while assigned < fraud_target:
        allocation[specs[idx % len(specs)].technique_id] += 1
        idx += 1
        assigned += 1
    return allocation


def _generate_fraud_rows(
    rng: random.Random,
    fraud_target: int,
    seeds: list[ScamSeed],
    victims: list[Wallet],
    collectors: list[Wallet],
    mules: list[Wallet],
    merchants: list[Wallet],
    start: datetime,
    days: int,
    start_index: int,
) -> tuple[list[dict[str, str]], list[ScamSeed]]:
    seeds_by_technique: dict[str, list[ScamSeed]] = defaultdict(list)
    for seed in seeds:
        seeds_by_technique[seed.technique_id].append(seed)

    target_by_technique = _allocate_minimum_coverage(fraud_target)
    rows: list[dict[str, str]] = []
    used_seeds: list[ScamSeed] = []
    cluster_id = 0

    for spec in TECHNIQUE_SPECS:
        target_rows = target_by_technique[spec.technique_id]
        produced = 0
        pool = seeds_by_technique.get(spec.technique_id) or [
            seed for seed in seeds if seed.technique_id == spec.technique_id
        ]
        while produced < target_rows:
            seed = rng.choices(pool, weights=[seed.weight for seed in pool], k=1)[0]
            used_seeds.append(seed)
            base_ts = _sample_timestamp(rng, start, days, off_hours=(seed.scenario == "off_hours_operation"))
            cluster = _fraud_cluster(
                rng=rng,
                seed=seed,
                cluster_id=cluster_id,
                victims=victims,
                collectors=collectors,
                mules=mules,
                merchants=merchants,
                base_ts=base_ts,
                start_index=start_index + len(rows),
            )
            take = min(len(cluster), target_rows - produced)
            rows.extend(cluster[:take])
            produced += take
            cluster_id += 1
    return rows[:fraud_target], used_seeds


def generate(
    rows: int,
    fraud_rate: float,
    seed_path: Path,
    seed_value: int,
    days: int,
    include_verified_reports: bool,
    verified_report_limit: int,
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    if rows < 100:
        raise ValueError("rows must be at least 100")
    if not 0 < fraud_rate < 0.5:
        raise ValueError("fraud-rate must be between 0 and 0.5")

    rng = random.Random(seed_value)
    catalog_seeds = _build_catalog_seeds()
    public_seeds = _load_public_seeds(seed_path)
    verified_seeds: list[ScamSeed] = []
    verified_meta: dict[str, Any] = {"loaded_verified_reports": 0, "database_url": None}
    if include_verified_reports:
        verified_seeds, verified_meta = _load_verified_report_seeds(verified_report_limit)

    all_seeds = catalog_seeds + public_seeds + verified_seeds
    fraud_target = max(1, round(rows * fraud_rate))
    legit_target = rows - fraud_target
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)

    legit_wallets = _make_wallets(rng, max(2000, rows // 5), LEGIT_PROVIDERS, "legit")
    victim_wallets = _make_wallets(rng, max(400, rows // 25), PROVIDERS, "victim")
    collector_wallets = _make_wallets(rng, max(120, rows // 120), PROVIDERS, "fraud", regional=True)
    mule_wallets = _make_wallets(rng, max(180, rows // 100), PROVIDERS, "fraud", regional=True)
    merchant_wallets = _make_wallets(rng, max(80, rows // 180), ["zanaco", "fnb", "absa", "stanbic", "mtn", "airtel"], "merchant")

    legit_rows = [
        _legit_row(rng, legit_wallets, _sample_timestamp(rng, start, days), f"real_seeded_{index:08d}")
        for index in range(legit_target)
    ]

    fraud_rows, used_seeds = _generate_fraud_rows(
        rng=rng,
        fraud_target=fraud_target,
        seeds=all_seeds,
        victims=victim_wallets,
        collectors=collector_wallets,
        mules=mule_wallets,
        merchants=merchant_wallets,
        start=start,
        days=days,
        start_index=legit_target,
    )

    rows_out = sorted(legit_rows + fraud_rows, key=lambda row: row["timestamp"])
    for index, row in enumerate(rows_out):
        row["row_id"] = f"real_seeded_{index:08d}"

    seed_usage = Counter(seed.seed_id for seed in used_seeds)
    provenance_usage = Counter(seed.provenance_type for seed in used_seeds)
    technique_row_counts = Counter(row["technique_id"] for row in rows_out if row["is_fraud"] == "true")
    scenario_usage = Counter(row["scenario"] for row in rows_out if row["is_fraud"] == "true")
    observability_counts = Counter(row["observability"] for row in rows_out if row["is_fraud"] == "true")
    technique_manifest = {}
    spec_lookup = _spec_by_id()
    for spec in TECHNIQUE_SPECS:
        technique_manifest[spec.technique_id] = {
            "name": spec.technique_name,
            "scenario": spec.scenario,
            "observability": spec.observability,
            "rows": int(technique_row_counts.get(spec.technique_id, 0)),
            "covered": technique_row_counts.get(spec.technique_id, 0) > 0,
        }

    manifest = {
        "dataset": "FraudSense Zambia Full Matrix Synthetic Training v3",
        "generated_on": date.today().isoformat(),
        "rows": len(rows_out),
        "fraud_rows": fraud_target,
        "legit_rows": legit_target,
        "fraud_rate": fraud_target / len(rows_out),
        "days": days,
        "seed_library_path": str(seed_path),
        "seed_count": len(all_seeds),
        "catalog_seed_count": len(catalog_seeds),
        "public_seed_count": len(public_seeds),
        "verified_report_seed_count": len(verified_seeds),
        "verified_report_ingest": verified_meta,
        "seed_usage": dict(sorted(seed_usage.items())),
        "scenario_usage": dict(sorted(scenario_usage.items())),
        "provenance_usage": dict(sorted(provenance_usage.items())),
        "observability_counts": dict(sorted(observability_counts.items())),
        "technique_coverage": technique_manifest,
        "coverage_summary": {
            "known_matrix_techniques": len(TECHNIQUE_SPECS),
            "covered_techniques": sum(1 for item in technique_manifest.values() if item["covered"]),
            "full_matrix_coverage": all(item["covered"] for item in technique_manifest.values()),
            "proxy_only_techniques": sorted([spec.technique_id for spec in TECHNIQUE_SPECS if spec.observability == "proxy"]),
        },
        "realism_controls": {
            "fraud_clusters": True,
            "shared_collector_accounts": True,
            "shared_mule_accounts": True,
            "hard_negative_rate": round(sum(int(row["is_hard_negative"]) for row in rows_out if row["is_fraud"] == "false") / max(1, legit_target), 4),
            "subtle_fraud_rate": round(sum(int(row["is_subtle_fraud"]) for row in rows_out if row["is_fraud"] == "true") / max(1, fraud_target), 4),
        },
        "limitations": [
            "This covers the full known FraudSense technique matrix, not every possible future scam variant.",
            "Rows are synthetic expansions of catalog knowledge, public reporting, and community evidence, not real transaction records.",
            "Techniques marked proxy rely on approximations because provider/carrier telemetry is not available in the current dataset schema.",
        ],
    }
    return rows_out, manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=10000)
    parser.add_argument("--fraud-rate", type=float, default=0.12)
    parser.add_argument("--days", type=int, default=180)
    parser.add_argument("--seed", type=int, default=260)
    parser.add_argument("--seed-library", type=Path, default=SEED_LIBRARY)
    parser.add_argument("--verified-report-limit", type=int, default=500)
    parser.add_argument("--no-verified-reports", action="store_true")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    generated, manifest = generate(
        rows=args.rows,
        fraud_rate=args.fraud_rate,
        seed_path=args.seed_library,
        seed_value=args.seed,
        days=args.days,
        include_verified_reports=not args.no_verified_reports,
        verified_report_limit=args.verified_report_limit,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(generated[0].keys()))
        writer.writeheader()
        writer.writerows(generated)

    manifest_path = args.output.with_suffix(".manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"csv": str(args.output), "manifest": str(manifest_path), **manifest}, indent=2))


if __name__ == "__main__":
    main()
