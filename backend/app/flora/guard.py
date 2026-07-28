from dataclasses import dataclass
from typing import Any, Dict, List

from sqlalchemy.ext.asyncio import AsyncSession

from app.flora.agents import FloraDecision, evaluate_transaction_signal
from app.flora.watchers import evaluate_watchers, FloraWatcherResult


@dataclass(frozen=True)
class FloraPrecheckResult:
    decision: FloraDecision
    watchers: List[FloraWatcherResult]
    combined_risk: float


async def evaluate_precheck(db: AsyncSession, event: Dict[str, Any]) -> FloraPrecheckResult:
    watchers = await evaluate_watchers(db, event)
    base_risk = float(event.get("risk_score") or 0.0)
    combined_risk = max([base_risk] + [w.risk_score for w in watchers])
    decision = evaluate_transaction_signal({
        "risk_score": combined_risk,
        "payload": event.get("payload") or {},
    })
    return FloraPrecheckResult(
        decision=decision,
        watchers=watchers,
        combined_risk=combined_risk,
    )
