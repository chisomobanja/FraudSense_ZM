"""
Integration layer between the existing FraudSense scoring pipeline and the Manager/Agent system.

This allows the legacy scoring pipeline to optionally dispatch tasks to agents
and incorporate agent results into the final fraud score.
"""

from typing import Any, Dict, List, Optional, Tuple

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.manager import agent_manager
from app.agent.models import AgentType, TaskStatus

logger = structlog.get_logger()

# Mapping of detection tasks to agent types that can handle them
TASK_TO_AGENT_TYPE = {
    "score_velocity": AgentType.VELOCITY,
    "score_graph": AgentType.GRAPH,
    "score_behavioral": AgentType.BEHAVIORAL,
    "score_classifier": AgentType.XGBOOST,
    "score_anomaly": AgentType.ANOMALY,
    "score_impossible_travel": AgentType.IMPOSSIBLE_TRAVEL,
    "score_cash_out": AgentType.CASH_OUT,
    "score_merchant_collusion": AgentType.MERCHANT_COLLUSION,
    "score_temporal": AgentType.TEMPORAL,
    "score_community": AgentType.COMMUNITY,
}


async def dispatch_detection_tasks(
    db: AsyncSession, transaction_data: Dict[str, Any]
) -> Dict[str, Dict[str, Any]]:
    """
    Dispatch scoring tasks to registered agents for each detection type.
    Returns a dict of task_type -> agent result (or empty if no agent available).
    """
    results: Dict[str, Dict[str, Any]] = {}

    for task_type, agent_type in TASK_TO_AGENT_TYPE.items():
        task = await agent_manager.dispatch_task(
            db=db,
            task_type=task_type,
            payload=transaction_data,
            agent_type=agent_type,
            transaction_id=transaction_data.get("id"),
        )
        if task:
            results[task_type] = {
                "task_id": task.id,
                "agent_id": task.agent_id,
                "status": task.status.value,
            }

    return results


async def get_agent_scores(
    db: AsyncSession, task_ids: Dict[str, str]
) -> Dict[str, Optional[Dict[str, Any]]]:
    """
    Poll for completed agent task results and return scores.
    """
    from sqlalchemy import select
    from app.agent.models import AgentTask

    results: Dict[str, Optional[Dict[str, Any]]] = {}
    for task_type, task_id in task_ids.items():
        result = await db.execute(select(AgentTask).where(AgentTask.id == task_id))
        task = result.scalar_one_or_none()
        if task and task.status == TaskStatus.COMPLETED and task.result:
            results[task_type] = task.result
        else:
            results[task_type] = None
    return results


async def score_with_agents(
    db: AsyncSession, transaction_data: Dict[str, Any]
) -> Tuple[float, List[str], Dict[str, Any]]:
    """
    Alternative scoring path: dispatch to agents, collect results, produce unified score.

    Returns (score, reasons, agent_results).
    Falls back to local scoring if no agents are available.
    """
    from app.services.fraud_scoring import fraud_scoring_service

    task_results = await dispatch_detection_tasks(db, transaction_data)

    if not task_results:
        logger.info("no_agents_available_falling_back_to_local")
        local = await fraud_scoring_service.score_transaction(transaction_data)
        return local["fraud_score"], local["fraud_reasons"], {}

    # Wait briefly for agent results (non-blocking poll)
    import asyncio
    await asyncio.sleep(0.5)

    agent_scores = await get_agent_scores(db, task_results)
    score = 0.0
    reasons: List[str] = []
    weight = 1.0 / max(len(agent_scores), 1)

    for task_type, result in agent_scores.items():
        if result and "score" in result:
            score += result["score"] * weight
        if result and "reasons" in result:
            reasons.extend(result["reasons"])

    # Apply risk policy
    risk_policy = fraud_scoring_service.risk_policy
    score = min(score, risk_policy.max_score)
    if score >= risk_policy.critical_threshold:
        reasons.append("CRITICAL: agent ensemble flagged high risk")
    elif score >= risk_policy.high_threshold:
        reasons.append("HIGH: agent ensemble flagged elevated risk")

    return score, reasons, agent_scores
