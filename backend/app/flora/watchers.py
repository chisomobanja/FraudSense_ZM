from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy.ext.asyncio import AsyncSession

from app.ml.velocity_engine import velocity_engine
from app.ml.graph_analyzer import graph_analyzer
from app.ml.drift_detector import drift_detector
from app.services.community_intelligence import check_community_reports


@dataclass(frozen=True)
class FloraWatcherResult:
    name: str
    risk_score: float
    reasons: list[str]
    payload: dict[str, Any]


async def evaluate_watchers(db: AsyncSession, event: Dict[str, Any]) -> List[FloraWatcherResult]:
    payload = event.get("payload") or {}
    results: List[FloraWatcherResult] = []

    sender = payload.get("sender_account") or ""
    receiver = payload.get("receiver_account") or ""
    amount = float(payload.get("amount") or 0.0)
    timestamp = event.get("timestamp")
    if not timestamp:
        timestamp = datetime.now(timezone.utc).timestamp()

    if sender:
        # Read-only: the scoring engine already recorded this transaction.
        v_score, v_reasons = await velocity_engine.check(sender, amount, float(timestamp), record=False)
        if v_score > 0:
            results.append(FloraWatcherResult(
                name="velocity_watcher",
                risk_score=v_score,
                reasons=v_reasons,
                payload={"account": sender, "amount": amount},
            ))

        g_score, g_reasons = graph_analyzer.score_account(sender)
        if g_score > 0:
            results.append(FloraWatcherResult(
                name="graph_watcher",
                risk_score=g_score,
                reasons=g_reasons,
                payload={"account": sender},
            ))

    if sender or receiver:
        community = await check_community_reports(db, sender_account=sender, receiver_account=receiver)
        if community.get("is_flagged"):
            results.append(FloraWatcherResult(
                name="community_watcher",
                risk_score=float(community.get("boost", 0.0)),
                reasons=community.get("reasons", []),
                payload={"categories": community.get("categories", []), "report_count": community.get("report_count", 0)},
            ))

    drift_report = drift_detector.get_latest_report()
    if drift_report:
        drift_score = float(drift_report.get("drift_score") or 0.0)
        if drift_score > 0:
            results.append(FloraWatcherResult(
                name="drift_watcher",
                risk_score=min(1.0, drift_score),
                reasons=[drift_report.get("recommendation", "drift_detected")],
                payload={"drifted_features": drift_report.get("drifted_features", [])},
            ))

    return results
