"""Export verified, real Zambian scam messages into a training-ready CSV.

This is the real-data counterpart to the synthetic datasets in datasets/ --
combined_authentic_smishing_scam_dataset.csv is Mozambique + generic UK/SG
spam, not Zambia, and none of it is a substitute for actual local scam text.

Source: ScamReport.message_text, populated when a community reporter pastes
the verbatim scam SMS/WhatsApp text (see CommunityReport.tsx). Only rows with
status='verified' are exported -- an unverified report is an allegation, not
a confirmed scam message, and must not silently become training ground truth
(the same discipline docs/FRAUD_DATA_AND_70_PERCENT_CONFIDENCE_PLAN.md
requires for transaction labels applies here).

This produces SCAM-ONLY examples. A text classifier needs legitimate ("ham")
examples too -- those aren't collected by this flow yet; see the note at the
bottom of the script output.

Usage:
    python scripts/export_scam_messages.py [--output PATH] [--min-length 10]
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.models.community import ScamReport, ReportStatus

DEFAULT_OUTPUT = Path(__file__).resolve().parent.parent.parent / "datasets" / "zambia_verified_scam_messages.csv"


async def fetch_verified_messages(min_length: int) -> list[ScamReport]:
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(ScamReport)
            .where(ScamReport.status == ReportStatus.VERIFIED)
            .where(ScamReport.message_text.is_not(None))
            .order_by(ScamReport.created_at.asc())
        )
        reports = result.scalars().all()
    return [r for r in reports if r.message_text and len(r.message_text.strip()) >= min_length]


def write_csv(reports: list[ScamReport], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "text", "label", "category", "country_context", "source_dataset", "created_at"])
        for r in reports:
            writer.writerow([
                r.id,
                r.message_text.strip(),
                "scam",
                r.category.value if hasattr(r.category, "value") else r.category,
                "Zambia",
                "fraudsense_community_verified",
                r.created_at.isoformat() if r.created_at else "",
            ])


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--min-length", type=int, default=10, help="Skip messages shorter than this (likely junk/placeholder text)")
    args = parser.parse_args()

    reports = await fetch_verified_messages(args.min_length)
    write_csv(reports, args.output)

    print(f"Exported {len(reports)} verified scam message(s) to {args.output}")
    if len(reports) < 50:
        print(
            "\nThis is too small to train anything on yet -- that's expected for a new "
            "collection flow, not a bug. Keep the moderation queue (require_analyst) "
            "reviewing incoming reports and re-run this export as volume grows."
        )
    print(
        "\nNote: this file is scam-only (label='scam' for every row). A real classifier "
        "needs legitimate ('ham') Zambian mobile-money message examples too -- those "
        "aren't collected anywhere yet and would need a separate, explicit opt-in "
        "collection flow, not scraped or assumed from other datasets."
    )


if __name__ == "__main__":
    asyncio.run(main())
