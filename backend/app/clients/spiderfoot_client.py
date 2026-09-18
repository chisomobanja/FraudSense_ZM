"""Thin async client for the SpiderFoot sidecar container's internal web API.

SpiderFoot's self-hosted web UI (sfwebui.py) is CherryPy-based and exposes
undocumented, unversioned, unauthenticated routes -- there is no official
public REST API for the open-source product (that's the paid SpiderFoot HX
product). This client targets the routes the web UI itself uses:

  POST /startscan                -> JSON ["SUCCESS", scan_id] or ["ERROR", message]
                                     (requires Accept: application/json, else it
                                     issues an HTTP redirect instead)
  GET  /scanstatus?id=<id>       -> JSON [scan_name, target, created, started,
                                     ended, status, riskmatrix]
  GET  /scaneventresults?id=<id> -> JSON array of rows; per sfwebui.py's own
                                     remapping: [timestamp, data, source_data,
                                     module, confidence, visibility, risk, hash,
                                     false_positive, parent_false_positive, event_type]
                                     -- event_type is index 10, NOT index 4.
  POST /scandelete?id=<id>       -> deletes a scan and its results

Verified live against our pinned commit (0f815a203afebf05c98b605dba5cf0475a0ee5fd,
labeled "SpiderFoot v4.0.0") on 2026-09-18 by reading sfwebui.py/sf.py/
spiderfoot/plugin.py directly and confirming with manual requests against the
running container. Three things the SpiderFoot source gets away with that
aren't obvious from the outside:

  1. `modulelist` and `typelist` are REQUIRED POST fields in startscan()'s
     signature (no defaults) -- CherryPy's dispatcher 404s if they're missing
     entirely, even though passing them as empty strings is fine.
  2. `usecase` is matched case-sensitively against each module's own `useCases`
     metadata (e.g. sfp_dnsresolve.py: `'useCases': ["Footprint", "Investigate",
     "Passive"]`), copied verbatim into the running config with no case
     normalization (spiderfoot/plugin.py's asdict(): `'group':
     self.meta.get('useCases', [])`). startscan()'s own docstring says
     lowercase ("passive, investigate, footprint, all") -- that docstring is
     simply wrong. Must be "Footprint" (capitalized) to match anything.
  3. SpiderFootHelpers.targetTypeFromString() requires a specific literal shape
     per type, not just "the digits" or "the name": PHONE_NUMBER needs a
     leading "+" (regex ^\\+[0-9]+$) -- bare digits match BGP_AS_OWNER
     instead. HUMAN_NAME needs the whole string wrapped in literal double
     quotes (regex ^".+\\s+.+"$) -- the quotes get stripped internally after
     type detection. Callers of start_scan() must format targets accordingly;
     this client does not do it for them since it doesn't know which caller's
     convention (E.164 vs local format, etc.) applies.

Because this surface is undocumented and can change between SpiderFoot
releases, every method here degrades to raising SpiderFootError rather than
crashing the caller -- deep_search_service treats that as "SpiderFoot
unavailable" and still returns whatever else it has (photo similarity).
Re-verify this client against the live response shape whenever the pinned
SpiderFoot image version changes (see docker-compose.prod.yml).
"""
import asyncio
import httpx
import structlog

from app.config import settings

logger = structlog.get_logger()


class SpiderFootError(Exception):
    pass


_client: httpx.AsyncClient | None = None


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(base_url=settings.SPIDERFOOT_BASE_URL, timeout=30.0)
    return _client


async def start_scan(target: str, scan_name: str) -> str:
    """Start a passive-only (usecase=Footprint) SpiderFoot scan.

    `target` must already be formatted for SpiderFoot's target-type sniffer --
    e.g. "+260971234567" for a phone number, '"Grace Mwale"' (with literal
    quote characters) for a person's name. See module docstring for why.

    Returns the SpiderFoot scan id.
    """
    client = _get_client()
    try:
        resp = await client.post(
            "/startscan",
            data={
                "scanname": scan_name,
                "scantarget": target,
                "modulelist": "",
                "typelist": "",
                "usecase": "Footprint",
            },
            headers={"Accept": "application/json"},
            follow_redirects=False,
        )
    except httpx.HTTPError as e:
        raise SpiderFootError(f"could not reach SpiderFoot sidecar: {e}") from e

    try:
        payload = resp.json()
    except ValueError as e:
        raise SpiderFootError(f"unexpected /startscan response (status={resp.status_code}, non-JSON body): {e}") from e

    if not isinstance(payload, list) or len(payload) != 2:
        raise SpiderFootError(f"unexpected /startscan response shape: {payload!r}")

    status, value = payload
    if status != "SUCCESS":
        raise SpiderFootError(f"SpiderFoot rejected the scan request: {value}")
    return str(value)


async def get_status(scan_id: str) -> str:
    client = _get_client()
    try:
        resp = await client.get("/scanstatus", params={"id": scan_id})
        resp.raise_for_status()
        data = resp.json()
    except httpx.HTTPError as e:
        raise SpiderFootError(f"could not reach SpiderFoot sidecar: {e}") from e
    except ValueError as e:
        raise SpiderFootError(f"SpiderFoot returned non-JSON status response: {e}") from e

    if not isinstance(data, list) or len(data) < 6:
        raise SpiderFootError(f"unexpected /scanstatus shape: {data!r}")
    return str(data[5])


async def wait_for_completion(scan_id: str) -> str:
    """Poll status until a terminal state or SPIDERFOOT_MAX_WAIT_SECONDS elapses."""
    elapsed = 0
    interval = settings.SPIDERFOOT_POLL_INTERVAL_SECONDS
    terminal = {"FINISHED", "ABORTED", "ERROR-FAILED"}
    while elapsed < settings.SPIDERFOOT_MAX_WAIT_SECONDS:
        status = await get_status(scan_id)
        if status in terminal:
            return status
        await asyncio.sleep(interval)
        elapsed += interval
    return "TIMEOUT"


async def get_results(scan_id: str) -> list[dict]:
    client = _get_client()
    try:
        resp = await client.get("/scaneventresults", params={"id": scan_id})
        resp.raise_for_status()
        rows = resp.json()
    except httpx.HTTPError as e:
        raise SpiderFootError(f"could not reach SpiderFoot sidecar: {e}") from e
    except ValueError as e:
        raise SpiderFootError(f"SpiderFoot returned non-JSON results response: {e}") from e

    if not isinstance(rows, list):
        raise SpiderFootError(f"unexpected /scaneventresults shape: {type(rows)}")

    results = []
    for row in rows:
        try:
            results.append({
                "timestamp": row[0],
                "value": row[1],
                "source_value": row[2],
                "module": row[3],
                # index 10, not 4 -- see module docstring. sfwebui.py's
                # scaneventresults() reorders the raw DB columns and puts
                # event type last, after confidence/visibility/risk/hash/fp.
                "event_type": row[10],
            })
        except (IndexError, TypeError):
            continue
    return results


async def delete_scan(scan_id: str) -> None:
    client = _get_client()
    try:
        await client.post("/scandelete", data={"id": scan_id})
    except httpx.HTTPError as e:
        logger.warning("spiderfoot_scan_delete_failed", scan_id=scan_id, error=str(e))
