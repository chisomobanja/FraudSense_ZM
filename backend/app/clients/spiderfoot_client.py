"""Thin async client for the SpiderFoot sidecar container's internal web API.

SpiderFoot's self-hosted web UI (sfwebui.py) is CherryPy-based and exposes
undocumented, unversioned, unauthenticated routes -- there is no official
public REST API for the open-source product (that's the paid SpiderFoot HX
product). This client targets the routes the web UI itself uses:

  POST /startscan            -> starts a scan, redirects to a URL containing ?id=<scan_id>
  GET  /scanstatus?id=<id>   -> JSON: [scan_name, target, created, started, ended, status]
  GET  /scaneventresults?id=<id> -> JSON array of [timestamp, data, source_data,
                                     module, type, ..., risk] result rows
  POST /scandelete?id=<id>   -> deletes a scan and its results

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


async def start_scan(target: str, target_type: str, scan_name: str) -> str:
    """Start a passive-only SpiderFoot scan. Returns the SpiderFoot scan id."""
    client = _get_client()
    try:
        resp = await client.post(
            "/startscan",
            data={
                "scanname": scan_name,
                "scantarget": target,
                "typelist": f"type_{target_type}",
                "usecase": settings.SPIDERFOOT_USE_CASE,
            },
            follow_redirects=False,
        )
    except httpx.HTTPError as e:
        raise SpiderFootError(f"could not reach SpiderFoot sidecar: {e}") from e

    location = resp.headers.get("location", "")
    if "id=" not in location:
        raise SpiderFootError(f"unexpected /startscan response (status={resp.status_code}, location={location!r})")
    scan_id = location.split("id=")[-1].split("&")[0]
    if not scan_id:
        raise SpiderFootError("SpiderFoot did not return a scan id")
    return scan_id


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
                "event_type": row[4],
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
