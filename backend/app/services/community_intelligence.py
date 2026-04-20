"""
Community intelligence service.

Checks verified scam reports against transaction accounts in real time,
and exports report data for ML retraining.
"""
from typing import Dict, Any, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from app.models.community import ScamReport, ReportStatus
import structlog
import re

logger = structlog.get_logger()

# Score boost applied when a number is directly matched in verified reports.
# High enough to push most combined scores into HIGH or CRITICAL range.
VERIFIED_MATCH_BOOST = 0.45

# Minimum score floor for any verified number — guarantees at least HIGH risk.
VERIFIED_MATCH_FLOOR = 0.76

CATEGORY_LABELS = {
    "mobile_money_fraud": "Mobile money fraud",
    "impersonation": "Impersonation scam",
    "phishing": "Phishing attack",
    "investment_scam": "Investment / Ponzi scam",
    "loan_fraud": "Fake loan scam",
    "other": "Reported scam activity",
}


def _canonical_forms(number: str) -> List[str]:
    """Return both local (0XXXXXXXXX) and international (+260XXXXXXXXX) forms."""
    n = re.sub(r"[\s\-()]", "", number)
    if n.startswith("+260") and len(n) == 13:
        return [n, "0" + n[4:]]
    if n.startswith("260") and len(n) == 12:
        return ["+" + n, "0" + n[3:]]
    if n.startswith("0") and len(n) == 10:
        return [n, "+260" + n[1:]]
    if len(n) == 9 and re.match(r"^\d{9}$", n):
        return ["0" + n, "+260" + n]
    return [n]


async def check_community_reports(
    db: AsyncSession,
    sender_account: str,
    receiver_account: str,
) -> Dict[str, Any]:
    """
    Check both accounts against verified community reports.
    Returns flagging details to be merged into fraud scoring.
    """
    raw_accounts = [(sender_account, "Sender"), (receiver_account, "Receiver")]
    account_forms: List[tuple[str, str, List[str]]] = []
    for raw, label in raw_accounts:
        if raw:
            forms = _canonical_forms(raw)
            if forms:
                account_forms.append((raw, label, forms))

    if not account_forms:
        return {"is_flagged": False, "boost": 0.0, "reasons": []}

    all_forms = [f for _, _, forms in account_forms for f in forms]

    result = await db.execute(
        select(ScamReport).where(
            ScamReport.status == ReportStatus.VERIFIED,
            ScamReport.phone_number.in_(all_forms),
        )
    )
    reports: List[ScamReport] = list(result.scalars().all())

    if not reports:
        return {"is_flagged": False, "boost": 0.0, "reasons": []}

    categories = list({r.category.value for r in reports})
    reasons = []

    for report in reports:
        report_forms = set(_canonical_forms(report.phone_number))
        label = CATEGORY_LABELS.get(report.category.value, "Reported scam")

        for raw, role, forms in account_forms:
            if report_forms & set(forms):
                reasons.append(
                    f"{role} {raw} has {report.upvotes + 1} community report(s): {label}"
                )

    logger.info(
        "community_flag_hit",
        sender=sender_account,
        receiver=receiver_account,
        reports=len(reports),
        categories=categories,
    )

    return {
        "is_flagged": True,
        "boost": VERIFIED_MATCH_BOOST,
        "floor": VERIFIED_MATCH_FLOOR,
        "reasons": list(dict.fromkeys(reasons)),  # deduplicate, preserve order
        "categories": categories,
        "report_count": len(reports),
    }


async def export_reports_for_training(db: AsyncSession) -> List[Dict[str, Any]]:
    """
    Return all verified community reports as plain dicts for use in model retraining.
    """
    result = await db.execute(
        select(ScamReport).where(ScamReport.status == ReportStatus.VERIFIED)
    )
    reports = result.scalars().all()
    return [
        {
            "phone_number": r.phone_number,
            "category": r.category.value,
            "upvotes": r.upvotes,
            "description": r.description or "",
        }
        for r in reports
    ]
