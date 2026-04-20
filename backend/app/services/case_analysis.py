"""
Self-contained fraud case analysis engine.
Uses ML scores, alert types, community intelligence, and transaction
patterns to produce a structured assessment — no external APIs.
"""
from typing import Dict, Any, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.models.case import Case
from app.models.alert import Alert
from app.models.transaction import Transaction
from app.models.community import ScamReport, ReportStatus
from app.services.community_intelligence import _canonical_forms


PATTERN_LABELS = {
    "mobile_money_fraud": "Mobile Money Fraud",
    "impersonation": "Impersonation / Social Engineering",
    "phishing": "Phishing Attack",
    "investment_scam": "Investment / Ponzi Scheme",
    "loan_fraud": "Fake Loan Scam",
    "velocity_breach": "Velocity Breach",
    "account_takeover": "Account Takeover",
    "fraud_ring": "Fraud Ring / Mule Network",
    "anomaly": "Statistical Anomaly",
    "unknown": "Unclassified Suspicious Activity",
}

HIGH_RISK_HOURS = {0, 1, 2, 3, 23}

HIGH_RISK_MERCHANTS = {
    "betting_gambling": "betting/gambling",
    "crypto_exchange": "crypto exchange",
    "mobile_money_transfer": "mobile money transfer",
    "atm_withdrawal": "ATM withdrawal",
}

ACTIONS = {
    "BLOCK": (
        "Block all suspect accounts immediately and freeze pending transactions. "
        "File a Suspicious Activity Report (SAR) with the Financial Intelligence Centre (FIC Zambia). "
        "Notify the relevant mobile money provider fraud team (MTN, Airtel, or Zamtel)."
    ),
    "ESCALATE": (
        "Escalate to senior analyst and legal team. Preserve all transaction evidence. "
        "Request the mobile money provider place a watch on flagged accounts. "
        "Prepare SAR documentation for FIC submission."
    ),
    "REVIEW": (
        "Request supporting documentation from the account holder. "
        "Place transactions under review and hold pending disbursements. "
        "Cross-reference suspect accounts against other open cases."
    ),
    "MONITOR": (
        "Flag accounts for enhanced velocity monitoring. "
        "Set automated alerts on the next transaction from these accounts. "
        "No immediate block required — continue watching activity."
    ),
}

PATTERN_PRIORITY = [
    "fraud_ring", "account_takeover", "investment_scam",
    "impersonation", "phishing", "mobile_money_fraud",
    "loan_fraud", "velocity_breach", "anomaly",
]


async def analyse_case(db: AsyncSession, case: Case) -> Dict[str, Any]:
    # Load alerts + their transactions
    alerts_res = await db.execute(
        select(Alert)
        .options(selectinload(Alert.transaction))
        .where(Alert.case_id == case.id)
    )
    alerts: List[Alert] = list(alerts_res.scalars().all())
    transactions: List[Transaction] = [a.transaction for a in alerts if a.transaction]

    # Collect all account numbers in scope
    all_accounts: set[str] = set()
    if case.subject_account:
        all_accounts.add(case.subject_account)
    for acc in (case.suspect_accounts or []):
        all_accounts.add(acc)
    for tx in transactions:
        all_accounts.add(tx.sender_account)
        all_accounts.add(tx.receiver_account)

    # Community report lookup — exact canonical match
    all_forms = [f for acc in all_accounts for f in _canonical_forms(acc)]
    comm_res = await db.execute(
        select(ScamReport).where(
            ScamReport.status == ReportStatus.VERIFIED,
            ScamReport.phone_number.in_(all_forms),
        )
    )
    community_reports: List[ScamReport] = list(comm_res.scalars().all())

    # ── Score statistics ───────────────────────────────────────────────────────
    fraud_scores = [t.fraud_score for t in transactions if t.fraud_score is not None]
    amounts = [t.amount for t in transactions]
    avg_fraud = sum(fraud_scores) / len(fraud_scores) if fraud_scores else 0.0
    max_fraud = max(fraud_scores, default=0.0)

    # ── Pattern detection ──────────────────────────────────────────────────────
    patterns: set[str] = set()
    indicators: List[str] = []

    # 1. Community intelligence hits
    hit_accounts: set[str] = set()
    hit_categories: set[str] = set()
    for report in community_reports:
        r_forms = set(_canonical_forms(report.phone_number))
        for acc in all_accounts:
            if set(_canonical_forms(acc)) & r_forms:
                hit_accounts.add(acc)
                hit_categories.add(report.category.value)
    if hit_accounts:
        patterns.update(hit_categories)
        indicators.append(
            f"{len(hit_accounts)} account(s) matched {len(community_reports)} verified "
            f"community scam report(s) — known fraudster number(s)"
        )

    # 2. Alert-type signals
    alert_types = {a.alert_type.value for a in alerts}
    signal_map = {
        "velocity_breach": "Velocity breach — multiple rapid transactions detected",
        "account_takeover": "Behavioral model flagged account takeover indicators",
        "fraud_ring": "Graph analyzer identified fraud ring / mule network links",
        "anomaly_detected": "Isolation Forest flagged statistically abnormal transaction pattern",
    }
    for atype, msg in signal_map.items():
        if atype in alert_types:
            patterns.add(atype.replace("anomaly_detected", "anomaly").replace("_detected", ""))
            indicators.append(msg)

    # 3. Time-of-day (night transactions)
    night_txs = [t for t in transactions if t.created_at.hour in HIGH_RISK_HOURS]
    if night_txs:
        hours = sorted({t.created_at.hour for t in night_txs})
        indicators.append(
            f"{len(night_txs)} transaction(s) at high-fraud hours "
            f"({', '.join(f'{h:02d}:00' for h in hours)})"
        )

    # 4. VPN/proxy usage
    masked = [t for t in transactions if t.is_vpn or t.is_proxy]
    if masked:
        indicators.append(
            f"{len(masked)} transaction(s) routed through VPN or proxy — identity concealment"
        )

    # 5. High-risk merchant categories
    risky_merchants = {
        t.merchant_category for t in transactions
        if t.merchant_category in HIGH_RISK_MERCHANTS
    }
    if risky_merchants:
        labels = [HIGH_RISK_MERCHANTS[m] for m in risky_merchants]
        indicators.append(f"High-risk merchant categories: {', '.join(labels)}")

    # 6. Amount signals
    if amounts:
        max_amt = max(amounts)
        total_amt = sum(amounts)
        if max_amt > 50_000:
            indicators.append(
                f"Very large single transaction: {max_amt:,.0f} ZMW (above 50K threshold)"
            )
        elif max_amt > 10_000:
            indicators.append(
                f"Significant transaction amounts: max {max_amt:,.0f} ZMW, "
                f"total {total_amt:,.0f} ZMW"
            )

    # 7. Score-level indicator
    if max_fraud >= 0.90:
        indicators.append(
            f"XGBoost fraud score {max_fraud:.0%} (max) — well above CRITICAL threshold"
        )
    elif max_fraud >= 0.75:
        indicators.append(f"XGBoost fraud score {max_fraud:.0%} — in CRITICAL range")
    elif max_fraud >= 0.45:
        indicators.append(f"XGBoost fraud score {max_fraud:.0%} — in MEDIUM risk range")

    # 8. Collect ML signal reasons
    ml_signals: List[str] = []
    for t in transactions:
        for r in (t.fraud_reasons or []):
            if r not in ml_signals:
                ml_signals.append(r)

    # ── Network assessment ─────────────────────────────────────────────────────
    sender_set = {t.sender_account for t in transactions}
    receiver_set = {t.receiver_account for t in transactions}
    shared_nodes = sender_set & receiver_set
    is_ring = len(shared_nodes) > 0 and len(transactions) >= 3

    # ── Primary pattern classification ────────────────────────────────────────
    primary = next(
        (p for p in PATTERN_PRIORITY if p in patterns),
        "mobile_money_fraud" if transactions else "unknown",
    )

    # ── Confidence ────────────────────────────────────────────────────────────
    if max_fraud >= 0.90 or (community_reports and max_fraud >= 0.65):
        confidence = "HIGH"
    elif max_fraud >= 0.75 or community_reports:
        confidence = "MEDIUM"
    else:
        confidence = "LOW"

    # ── Recommended action ────────────────────────────────────────────────────
    if max_fraud >= 0.90 or community_reports or "fraud_ring" in patterns or "account_takeover" in patterns:
        action = "BLOCK"
    elif max_fraud >= 0.75 or "velocity_breach" in patterns:
        action = "ESCALATE"
    elif max_fraud >= 0.45:
        action = "REVIEW"
    else:
        action = "MONITOR"

    # ── SAR draft ─────────────────────────────────────────────────────────────
    suspect_list = ", ".join(sorted(all_accounts)[:6]) or "Unknown"
    sar_lines = [
        f"Case Reference: {case.case_number}",
        f"Fraud Pattern: {PATTERN_LABELS.get(primary, primary)}",
        f"Subject/Suspect Accounts: {suspect_list}",
        f"Transactions Reviewed: {len(transactions)}",
        f"Total Value at Risk: {case.total_amount_at_risk or (sum(amounts) if amounts else 0):,.2f} ZMW",
        f"ML Fraud Score: {max_fraud:.0%} (peak), {avg_fraud:.0%} (average across transactions)",
        f"Community Report Matches: {len(community_reports)}",
        "Basis for Suspicion:",
    ]
    for ind in indicators[:4]:
        sar_lines.append(f"  - {ind}")

    return {
        "pattern": PATTERN_LABELS.get(primary, primary),
        "confidence": confidence,
        "risk_summary": {
            "avg_fraud_score": round(avg_fraud, 3),
            "max_fraud_score": round(max_fraud, 3),
            "community_hits": len(community_reports),
            "alert_count": len(alerts),
            "transaction_count": len(transactions),
            "total_zmw": round(sum(amounts), 2) if amounts else 0.0,
        },
        "key_indicators": indicators,
        "ml_signals": ml_signals[:8],
        "patterns_detected": sorted(patterns),
        "network": {
            "unique_accounts": len(all_accounts),
            "known_scammer_accounts": sorted(hit_accounts),
            "ring_detected": is_ring,
        },
        "recommended_action": action,
        "action_detail": ACTIONS[action],
        "sar_draft": "\n".join(sar_lines),
    }
