"""
Maps alert types, case patterns, velocity rules, graph signals,
and community categories to FZ-TXXX technique IDs.

Central registry for the Fraud TTP Matrix.
"""
from app.models.alert import AlertType

# AlertType → technique_id mapping
ALERT_TYPE_TO_TECHNIQUE: dict[AlertType, str] = {
    AlertType.VELOCITY_BREACH: "FZ-T010",
    AlertType.ACCOUNT_TAKEOVER: "FZ-T001",
    AlertType.FRAUD_RING: "FZ-T030",
    AlertType.ANOMALY_DETECTED: "FZ-T001",
    AlertType.UNUSUAL_LOCATION: "FZ-T022",
    AlertType.LARGE_TRANSACTION: "FZ-T014",
    AlertType.HIGH_RISK_TRANSACTION: "FZ-T011",
    AlertType.DEVICE_MISMATCH: "FZ-T003",
}

# Case analysis patterns → technique_id
CASE_PATTERN_TO_TECHNIQUE: dict[str, str] = {
    "mobile_money_fraud": "FZ-T011",
    "impersonation": "FZ-T040",
    "phishing": "FZ-T041",
    "investment_scam": "FZ-T043",
    "loan_fraud": "FZ-T042",
    "velocity_breach": "FZ-T010",
    "account_takeover": "FZ-T001",
    "fraud_ring": "FZ-T030",
    "anomaly": "FZ-T001",
}

# Velocity rule names → technique_id
VELOCITY_RULE_TO_TECHNIQUE: dict[str, str] = {
    "5_in_2min": "FZ-T010",
    "10_in_10min": "FZ-T010",
    "3_large_in_1hr": "FZ-T010",
    "20_in_1hr": "FZ-T010",
    "50_in_24hr": "FZ-T010",
    "agent_wallet_volume": "FZ-T054",
}

# Graph analyzer scoring → technique_id
GRAPH_SCORE_TO_TECHNIQUE: dict[str, str] = {
    "degree_high": "FZ-T030",
    "betweenness_high": "FZ-T031",
    "flagged_neighbors": "FZ-T034",
    "fan_out": "FZ-T032",
    "agent_intermediate_hop": "FZ-T054",
}

# Community intel categories → technique_id
COMMUNITY_CATEGORY_TO_TECHNIQUE: dict[str, str] = {
    "mobile_money_fraud": "FZ-T011",
    "impersonation": "FZ-T040",
    "phishing": "FZ-T041",
    "investment_scam": "FZ-T043",
    "loan_fraud": "FZ-T042",
    "other": "FZ-T040",
}


def technique_for_alert_type(alert_type: AlertType) -> str | None:
    return ALERT_TYPE_TO_TECHNIQUE.get(alert_type)


def technique_for_case_pattern(pattern: str) -> str | None:
    return CASE_PATTERN_TO_TECHNIQUE.get(pattern)


def technique_for_velocity_rule(rule_name: str) -> str | None:
    return VELOCITY_RULE_TO_TECHNIQUE.get(rule_name)


def technique_for_graph_signal(signal: str) -> str | None:
    return GRAPH_SCORE_TO_TECHNIQUE.get(signal)


def technique_for_community_category(category: str) -> str | None:
    return COMMUNITY_CATEGORY_TO_TECHNIQUE.get(category)


GAP_DETECTOR_TO_TECHNIQUE: dict[str, str] = {
    "impossible_travel": "FZ-T024",
    "cash_out": "FZ-T052",
    "merchant_collusion": "FZ-T035",
    "temporal_pattern": "FZ-T053",
    "sim_swap": "FZ-T004",
    "bulk_sim_fabrication": "FZ-T055",
    "ussd_exploitation": "FZ-T056",
    "cross_border_abuse": "FZ-T057",
}


def technique_for_gap_detector(detector_name: str) -> str | None:
    return GAP_DETECTOR_TO_TECHNIQUE.get(detector_name)
