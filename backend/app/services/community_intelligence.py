"""
Community intelligence service.

Checks verified scam reports against transaction accounts in real time,
and exports report data for ML retraining.
"""
from typing import Dict, Any, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from app.models.community import ScamReport, ReportStatus
from app.config import settings
from app.ml.normalization import canonical_account
import structlog
import re

logger = structlog.get_logger()

CATEGORY_LABELS = {
    "mobile_money_fraud": "Mobile money fraud",
    "impersonation": "Impersonation scam",
    "phishing": "Phishing attack",
    "investment_scam": "Investment / Ponzi scam",
    "loan_fraud": "Fake loan scam",
    "other": "Reported scam activity",
}


def _canonical_forms(number: str) -> List[str]:
    """Return every form a Zambian number may be stored/queried in.

    Reports were historically stored exactly as typed, so a report for "+260971234567"
    must match a lookup for "0971234567" and vice versa. Non-Zambian numbers and other
    identifiers are returned as-is.
    """
    raw = str(number or "").strip()
    compact = re.sub(r"[\s\-().]", "", raw)
    local = canonical_account(compact)
    if re.fullmatch(r"0\d{9}", local):
        core = local[1:]
        return [local, f"+260{core}", f"260{core}", core]
    return list(dict.fromkeys(f for f in (raw, compact) if f))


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
        "boost": settings.COMMUNITY_VERIFIED_MATCH_BOOST,
        "floor": settings.COMMUNITY_VERIFIED_MATCH_FLOOR,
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
