"""Fully self-hosted photo-reuse detection, shared by borrower verification
and deep search.

Checks an uploaded photo against the perceptual hashes of every photo
previously submitted to FraudSense through EITHER flow -- catches the same
photo reused across different fake identities/applications on this platform
(the same loan-stacking pattern the phone/NRC/email velocity check already
catches in lead_intelligence_service.py), regardless of whether the prior
submission was a loan application or an analyst's deep-search investigation.

This does NOT search the wider internet (no FOSS or free tool can do that --
see docs/production-deploy.md for why) and does NOT do facial recognition or
identity matching -- only whether the same image file (or a lightly edited
copy of it) was seen in a prior submission. Perceptual hashing can also
false-positive on low-detail images and false-negative on heavily
cropped/edited copies -- treat a match as a strong lead to verify visually,
not an automatic conclusion.
"""
import asyncio
from typing import List, Tuple

import imagehash
import structlog
from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.lead_intelligence import LeadFinding, LeadInvestigation, FindingStatus

logger = structlog.get_logger()

# Distances below this are treated as a near-identical/likely-identical image.
_CRITICAL_DISTANCE = 4


def _compute_hash_sync(photo_path: str) -> str:
    with Image.open(photo_path) as img:
        return str(imagehash.phash(img))


def _hamming_distance(hash_a: str, hash_b: str) -> int:
    return bin(int(hash_a, 16) ^ int(hash_b, 16)).count("1")


async def check_photo_reuse(
    photo_path: str | None,
    investigation_id: str,
    db: AsyncSession,
) -> Tuple[List[LeadFinding], str | None]:
    """Returns (findings, computed_photo_hash). computed_photo_hash is None
    if no photo was submitted or hashing failed."""
    if not photo_path:
        return [LeadFinding(
            check_type="photo_reuse", status=FindingStatus.INFO,
            title="No photo submitted",
            description="Submit a photo to check it against previously uploaded FraudSense photos.",
            score_impact=0.0, source="Photo Similarity (self-hosted)",
        )], None

    try:
        photo_hash = await asyncio.to_thread(_compute_hash_sync, photo_path)
    except Exception as e:
        logger.warning("photo_hash_failed", path=photo_path, error=str(e))
        return [LeadFinding(
            check_type="photo_reuse", status=FindingStatus.INFO,
            title="Photo could not be processed",
            description=f"Could not read the uploaded image: {str(e)[:120]}",
            score_impact=0.0, source="Photo Similarity (self-hosted)",
        )], None

    result = await db.execute(
        select(LeadInvestigation).where(
            LeadInvestigation.photo_hash.is_not(None),
            LeadInvestigation.id != investigation_id,
        )
    )
    candidates = result.scalars().all()

    matches = []
    for candidate in candidates:
        distance = _hamming_distance(photo_hash, candidate.photo_hash)
        if distance <= settings.PHOTO_SIMILARITY_MAX_DISTANCE:
            matches.append((candidate, distance))
    matches.sort(key=lambda m: m[1])

    if not matches:
        return [LeadFinding(
            check_type="photo_reuse", status=FindingStatus.CLEAN,
            title="Photo not seen in prior FraudSense submissions",
            description="No match against previously uploaded photos on this platform (borrower verification or "
                        "deep search). This does not mean the photo is unused elsewhere on the internet -- only that it's new to "
                        "FraudSense's own history.",
            score_impact=0.05, source="Photo Similarity (self-hosted)",
            details={"photo_hash": photo_hash},
        )], photo_hash

    closest_candidate, closest_distance = matches[0]
    status = FindingStatus.CRITICAL if closest_distance <= _CRITICAL_DISTANCE else FindingStatus.WARNING
    other_names = sorted({c.subject_name for c, _ in matches if c.subject_name})
    findings = [LeadFinding(
        check_type="photo_reuse", status=status,
        title=f"Photo matches {len(matches)} prior submission(s) on this platform",
        description=(
            f"This photo (or a near-identical copy) was already submitted to FraudSense "
            f"{len(matches)} time(s) before (borrower verification or deep search)"
            + (f", under the name(s): {', '.join(other_names)}" if other_names else "")
            + ". The same photo reused across different applications/identities is a strong loan-stacking / "
              "fake-identity signal. Perceptual-hash matching can occasionally false-positive on low-detail "
              "images (e.g. plain backgrounds) or false-negative on heavily cropped/edited copies -- visually "
              "compare the photos yourself before declining solely on this finding."
        ),
        score_impact=-0.5 if status == FindingStatus.CRITICAL else -0.25,
        source="Photo Similarity (self-hosted)",
        details={
            "photo_hash": photo_hash,
            "closest_distance": closest_distance,
            "match_count": len(matches),
            "matched_investigation_ids": [c.id for c, _ in matches[:10]],
        },
    )]
    return findings, photo_hash
