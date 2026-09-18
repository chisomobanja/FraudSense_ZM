"""Background job orchestrator for the "deep search" (name + phone + photo)
feature on the Deep Intel Lookup tab.

Runs the SpiderFoot OSINT aggregation and the self-hosted photo-similarity
check CONCURRENTLY (not sequentially, unlike the older synchronous checks in
lead_intelligence_service.py) since they're independent and each can take
tens of seconds. Designed to degrade gracefully: if SpiderFoot is
unreachable/misconfigured, the job still completes with whatever the photo
check found (and vice versa), landing on status=PARTIAL rather than FAILED
unless everything failed.
"""
import asyncio
from datetime import datetime

import structlog
from sqlalchemy import select

from app.clients import spiderfoot_client
from app.clients.spiderfoot_client import SpiderFootError
from app.database import AsyncSessionLocal
from app.models.lead_intelligence import LeadFinding, LeadInvestigation, FindingStatus, JobStatus
from app.services import photo_similarity_service
from app.services.lead_intelligence_service import lead_intelligence_service
from app.core.websocket import ws_manager

logger = structlog.get_logger()

# SpiderFoot's own event-type vocabulary is large and its "risk" isn't
# reliably machine-scorable from the undocumented web-UI API, so every
# SpiderFoot-sourced finding is informational by design -- a lead for a human
# to review, not an automated verdict. Cap how many we persist per scan so a
# noisy module set can't flood the DB/UI.
_MAX_FINDINGS_PER_SCAN = 25


async def run_job(investigation_id: str) -> None:
    async with AsyncSessionLocal() as db:
        investigation = await db.get(LeadInvestigation, investigation_id)
        if investigation is None:
            logger.error("deep_search_job_missing_investigation", investigation_id=investigation_id)
            return
        investigation.status = JobStatus.RUNNING
        await db.commit()

        subject_name = investigation.subject_name or ""
        subject_phone = investigation.subject_phone or ""
        photo_path = investigation.photo_path

        spiderfoot_result, photo_result = await asyncio.gather(
            _run_spiderfoot(subject_name, subject_phone),
            photo_similarity_service.check_photo_reuse(photo_path, investigation_id, db),
            return_exceptions=True,
        )

        findings: list[LeadFinding] = []
        errors: list[str] = []

        if isinstance(spiderfoot_result, Exception):
            logger.warning("deep_search_spiderfoot_failed", investigation_id=investigation_id, error=str(spiderfoot_result))
            errors.append(f"SpiderFoot OSINT check failed: {str(spiderfoot_result)[:200]}")
            findings.append(LeadFinding(
                check_type="osint_aggregation", status=FindingStatus.INFO,
                title="SpiderFoot OSINT check unavailable",
                description=str(spiderfoot_result)[:300],
                score_impact=0.0, source="SpiderFoot",
            ))
        else:
            sf_findings, scan_id = spiderfoot_result
            findings.extend(sf_findings)
            if scan_id:
                investigation.spiderfoot_scan_id = scan_id

        if isinstance(photo_result, Exception):
            logger.warning("deep_search_photo_check_failed", investigation_id=investigation_id, error=str(photo_result))
            errors.append(f"Photo similarity check failed: {str(photo_result)[:200]}")
            findings.append(LeadFinding(
                check_type="photo_reuse", status=FindingStatus.INFO,
                title="Photo similarity check unavailable",
                description=str(photo_result)[:300],
                score_impact=0.0, source="Photo Similarity (self-hosted)",
            ))
        else:
            photo_findings, photo_hash = photo_result
            findings.extend(photo_findings)
            if photo_hash:
                investigation.photo_hash = photo_hash

        for f in findings:
            f.investigation_id = investigation.id
            db.add(f)
        await db.flush()

        lead_intelligence_service._update_investigation(investigation, findings)

        if len(errors) >= 2:
            investigation.status = JobStatus.FAILED
            investigation.error_message = " | ".join(errors)
        elif errors:
            investigation.status = JobStatus.PARTIAL
            investigation.error_message = " | ".join(errors)
        else:
            investigation.status = JobStatus.COMPLETED

        investigation.completed = True
        investigation.completed_at = datetime.utcnow()
        await db.commit()

        try:
            await ws_manager.broadcast_all({
                "type": "deep_search_complete",
                "investigation_id": investigation.id,
                "status": investigation.status,
            })
        except Exception as e:
            logger.warning("deep_search_broadcast_failed", error=str(e))


def _phone_to_e164(subject_phone: str) -> str:
    """SpiderFoot's target-type sniffer requires a leading "+" to recognize a
    PHONE_NUMBER (regex ^\\+[0-9]+$) -- bare digits match BGP_AS_OWNER instead.
    subject_phone is already digits-only (see lead_intelligence_service._normalize).
    Same last-9-digits convention as _detect_carrier() elsewhere in this codebase.
    """
    local9 = subject_phone[-9:] if len(subject_phone) >= 9 else subject_phone
    return f"+260{local9}"


def _name_to_spiderfoot_target(subject_name: str) -> str:
    """SpiderFoot's target-type sniffer requires a HUMAN_NAME target to be the
    whole string wrapped in literal double-quote characters (regex ^".+\\s+.+"$)
    -- stripped internally after type detection, in startscan() itself."""
    return f'"{subject_name}"'


async def _run_spiderfoot(subject_name: str, subject_phone: str) -> tuple[list[LeadFinding], str | None]:
    findings: list[LeadFinding] = []
    scan_id: str | None = None

    phone_scan_id = None
    try:
        phone_target = _phone_to_e164(subject_phone)
        phone_scan_id = await spiderfoot_client.start_scan(phone_target, f"deep-search-phone-{subject_phone}")
    except SpiderFootError as e:
        findings.append(LeadFinding(
            check_type="osint_aggregation", status=FindingStatus.INFO,
            title="SpiderFoot phone scan could not be started",
            description=str(e)[:300], score_impact=0.0, source="SpiderFoot",
        ))

    name_scan_id = None
    try:
        name_target = _name_to_spiderfoot_target(subject_name)
        name_scan_id = await spiderfoot_client.start_scan(name_target, f"deep-search-name-{subject_name}")
    except SpiderFootError as e:
        findings.append(LeadFinding(
            check_type="osint_aggregation", status=FindingStatus.INFO,
            title="SpiderFoot name scan could not be started",
            description=str(e)[:300], score_impact=0.0, source="SpiderFoot",
        ))

    if phone_scan_id is None and name_scan_id is None:
        raise SpiderFootError("SpiderFoot sidecar unreachable or misconfigured")

    scan_id = phone_scan_id or name_scan_id

    for label, sid in (("phone", phone_scan_id), ("name", name_scan_id)):
        if sid is None:
            continue
        try:
            final_status = await spiderfoot_client.wait_for_completion(sid)
            if final_status == "TIMEOUT":
                findings.append(LeadFinding(
                    check_type="osint_aggregation", status=FindingStatus.WARNING,
                    title=f"SpiderFoot {label} scan did not finish in time",
                    description="Showing partial results collected before the wait budget was exhausted.",
                    score_impact=0.0, source="SpiderFoot",
                ))
            results = await spiderfoot_client.get_results(sid)
            for row in results[:_MAX_FINDINGS_PER_SCAN]:
                findings.append(LeadFinding(
                    check_type="osint_aggregation", status=FindingStatus.INFO,
                    title=f"{row.get('event_type', 'Finding')}: {str(row.get('value', ''))[:200]}",
                    description=f"Source module: {row.get('module', 'unknown')}",
                    score_impact=0.0, source=f"SpiderFoot/{row.get('module', 'unknown')}",
                    details={"raw_event_type": row.get("event_type"), "source_value": row.get("source_value")},
                ))
            await spiderfoot_client.delete_scan(sid)
        except SpiderFootError as e:
            findings.append(LeadFinding(
                check_type="osint_aggregation", status=FindingStatus.INFO,
                title=f"SpiderFoot {label} scan results unavailable",
                description=str(e)[:300], score_impact=0.0, source="SpiderFoot",
            ))

    if not any(f.check_type == "osint_aggregation" and f.status == FindingStatus.INFO and "unavailable" not in f.title and "could not be" not in f.title for f in findings):
        findings.append(LeadFinding(
            check_type="osint_aggregation", status=FindingStatus.CLEAN,
            title="No OSINT correlations found",
            description="SpiderFoot's passive modules did not surface any results for this name/phone.",
            score_impact=0.0, source="SpiderFoot",
        ))

    return findings, scan_id
