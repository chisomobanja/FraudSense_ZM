import asyncio
from datetime import datetime, timezone, timedelta
import random
from typing import Any, Dict, Optional

import structlog
from sqlalchemy import select, desc, func

from sqlalchemy.orm import selectinload

from app.database import AsyncSessionLocal
from app.models.alert import Alert, AlertStatus, AlertType
from app.models.case import Case, CasePriority, CaseStatus
from app.models.transaction import Transaction, TransactionStatus, RiskLevel
from app.models.user import UserRole
from app.models.flora import (
    FloraAction,
    FloraActionAudit,
    FloraActionStatus,
    FloraActionType,
    FloraAgent,
    FloraAgentHeartbeat,
    FloraAgentStatus,
    FloraDeployment,
    FloraDeploymentStatus,
    FloraDevice,
    FloraGroup,
    FloraGroupMember,
    FloraPolicy,
    FloraPolicyVersion,
    FloraSignal,
    FloraSignalStatus,
)
from app.core.websocket import ws_manager
from app.flora.agents import evaluate_transaction_signal
from app.flora.guard import evaluate_precheck
from app.flora.watchers import evaluate_watchers
from app.services.alert_service import create_fraud_alert

logger = structlog.get_logger()


class FloraRuntime:
    def __init__(self):
        self._queue: asyncio.Queue[Dict[str, Any]] = asyncio.Queue()
        self._task: asyncio.Task | None = None
        self._started = False
        self._last_status: str = "initializing"

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self._task = asyncio.create_task(self._run(), name="flora-runtime")
        logger.info("flora_runtime_started")

    async def stop(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._started = False
        logger.info("flora_runtime_stopped")

    async def publish(self, event: Dict[str, Any]) -> None:
        await self._queue.put(event)

    async def snapshot(self, tenant_id: str | None = None, db=None) -> Dict[str, Any]:
        if db is None:
            async with AsyncSessionLocal() as session:
                return await self._snapshot_inner(session, tenant_id)
        return await self._snapshot_inner(db, tenant_id)

    async def _snapshot_inner(self, db, tenant_id: str | None = None) -> Dict[str, Any]:
            def _maybe_tenant(query, model):
                if tenant_id and hasattr(model, "tenant_id"):
                    return query.where(model.tenant_id == tenant_id)
                return query

            deployments = (await db.execute(_maybe_tenant(
                select(FloraDeployment).order_by(FloraDeployment.created_at.desc()).limit(20), FloraDeployment
            ))).scalars().all()
            agents = (await db.execute(_maybe_tenant(
                select(FloraAgent).order_by(FloraAgent.created_at.desc()).limit(20), FloraAgent
            ))).scalars().all()
            devices = (await db.execute(_maybe_tenant(
                select(FloraDevice).order_by(FloraDevice.created_at.desc()).limit(20), FloraDevice
            ))).scalars().all()
            groups = (await db.execute(_maybe_tenant(
                select(FloraGroup).order_by(FloraGroup.created_at.desc()).limit(20), FloraGroup
            ))).scalars().all()
            policies = (await db.execute(_maybe_tenant(
                select(FloraPolicy).options(selectinload(FloraPolicy.versions)).order_by(FloraPolicy.created_at.desc()).limit(20), FloraPolicy
            ))).scalars().all()
            recent_signals = (await db.execute(_maybe_tenant(
                select(FloraSignal).order_by(FloraSignal.created_at.desc()).limit(20), FloraSignal
            ))).scalars().all()
            recent_actions = (await db.execute(_maybe_tenant(
                select(FloraAction).order_by(FloraAction.created_at.desc()).limit(20), FloraAction
            ))).scalars().all()
            recent_audits = (await db.execute(
                select(FloraActionAudit).order_by(FloraActionAudit.created_at.desc()).limit(20)
            )).scalars().all()
            counters = {
                "deployments": len(deployments),
                "agents": len(agents),
                "online_agents": sum(1 for a in agents if a.status == FloraAgentStatus.ONLINE),
                "devices": len(devices),
                "online_devices": sum(1 for d in devices if d.last_seen_at and (datetime.now(timezone.utc).replace(tzinfo=None) - d.last_seen_at).total_seconds() < 300),
                "groups": len(groups),
                "signals_24h": await self._count_since(db, FloraSignal, 24, tenant_id=tenant_id),
                "actions_24h": await self._count_since(db, FloraAction, 24, tenant_id=tenant_id),
            }
            return {
                "status": self._last_status,
                "deployments": deployments,
                "agents": agents,
                "devices": devices,
                "groups": groups,
                "policies": policies,
                "recent_signals": recent_signals,
                "recent_actions": recent_actions,
                "recent_audits": recent_audits,
                "counters": counters,
            }

    async def register_default_objects(self) -> None:
        async with AsyncSessionLocal() as db:
            existing = await db.execute(select(func.count()).select_from(FloraPolicy))
            if existing.scalar_one() == 0:
                policy = FloraPolicy(name="Default Flora Policy", description="Baseline Flora control-plane policy", scope={"deployment": "all"})
                db.add(policy)
                await db.flush()
                db.add(FloraPolicyVersion(
                    policy_id=policy.id,
                    version_tag="v1",
                    rules={"risk": {"high": 0.75, "critical": 0.85}, "actions": ["review", "hold", "block"]},
                    thresholds={"fraud_score_high": 0.75, "fraud_score_critical": 0.85},
                    notes="Initial Flora policy bundle",
                ))
            existing_dep = await db.execute(select(func.count()).select_from(FloraDeployment))
            if existing_dep.scalar_one() == 0:
                db.add_all([
                    FloraDeployment(name="Core backend", deployment_type="normal", status=FloraDeploymentStatus.ACTIVE, config={"channel": "api"}),
                    FloraDeployment(name="Browser extension", deployment_type="extension", status=FloraDeploymentStatus.ACTIVE, config={"channel": "extension"}),
                    FloraDeployment(name="Partner API", deployment_type="api", status=FloraDeploymentStatus.ACTIVE, config={"channel": "partner_api"}),
                ])
            await db.commit()

    async def _run(self) -> None:
        try:
            await self.register_default_objects()
            while True:
                event = await self._queue.get()
                try:
                    await self._process_event(event)
                except Exception as exc:
                    self._last_status = "degraded"
                    logger.exception("flora_event_failed", error=str(exc))
        except asyncio.CancelledError:
            logger.info("flora_runtime_cancelled")
            raise

    async def _process_event(self, event: Dict[str, Any]) -> None:
        async with AsyncSessionLocal() as db:
            tx = None
            tx_id = (event.get("payload") or {}).get("transaction_id")
            if tx_id:
                tx_result = await db.execute(select(Transaction).where(Transaction.id == tx_id))
                tx = tx_result.scalar_one_or_none()
            prechecked_action = event.get("prechecked_action")
            if event.get("flora_prechecked"):
                precheck = await evaluate_precheck(db, event)
                watcher_results = precheck.watchers
                combined_risk = precheck.combined_risk
                decision = precheck.decision
            else:
                watcher_results = await evaluate_watchers(db, event)
                combined_risk = max([float(event.get("risk_score", 0.0))] + [r.risk_score for r in watcher_results])
                decision = evaluate_transaction_signal({
                    "risk_score": combined_risk,
                    "payload": event.get("payload", {}),
                })
            signal = FloraSignal(
                tenant_id=event.get("tenant_id"),
                deployment_id=event.get("deployment_id"),
                agent_id=event.get("agent_id"),
                source=event.get("source", "transaction"),
                event_type=event.get("event_type", "unknown"),
                correlation_id=event.get("correlation_id"),
                payload=event.get("payload", event),
                risk_score=float(event.get("risk_score", 0.0)),
                status=FloraSignalStatus.RECEIVED,
            )
            db.add(signal)
            await db.flush()

            if prechecked_action:
                decision = evaluate_transaction_signal({
                    "risk_score": combined_risk,
                    "payload": signal.payload,
                })
                action_type_override = prechecked_action
            else:
                action_type_override = None
            action = FloraAction(
                signal_id=signal.id,
                tenant_id=signal.tenant_id,
                action_type=action_type_override or decision.action_type,
                status=FloraActionStatus.EXECUTED if (action_type_override or decision.action_type) in {FloraActionType.ALLOW, FloraActionType.REVIEW} else FloraActionStatus.PENDING,
                reason=decision.reason,
                target={"transaction_id": signal.payload.get("transaction_id"), "sender_account": signal.payload.get("sender_account")},
                action_metadata={"source": signal.source, "event_type": signal.event_type, "confidence": decision.confidence, "tags": decision.tags},
                executed_at=datetime.now(timezone.utc) if (action_type_override or decision.action_type) in {FloraActionType.ALLOW, FloraActionType.REVIEW} else None,
            )
            db.add(action)
            db.add(FloraActionAudit(
                action_id=action.id,
                actor="flora",
                status=action.status.value,
                message=action.reason,
                details={"risk_score": signal.risk_score},
            ))

            for watcher in watcher_results:
                watcher_signal = FloraSignal(
                    tenant_id=signal.tenant_id,
                    deployment_id=signal.deployment_id,
                    agent_id=signal.agent_id,
                    source=watcher.name,
                    event_type="watcher_signal",
                    correlation_id=signal.correlation_id,
                    payload={"reasons": watcher.reasons, **watcher.payload},
                    risk_score=watcher.risk_score,
                    status=FloraSignalStatus.PROCESSED,
                    processed_at=datetime.now(timezone.utc),
                )
                db.add(watcher_signal)

            signal.status = FloraSignalStatus.PROCESSED if action.action_type != FloraActionType.BLOCK else FloraSignalStatus.ESCALATED
            signal.processed_at = datetime.now(timezone.utc)

            if tx and action.action_type in {FloraActionType.HOLD, FloraActionType.BLOCK} and not event.get("flora_prechecked"):
                tx.status = TransactionStatus.UNDER_REVIEW if action.action_type == FloraActionType.HOLD else TransactionStatus.FLAGGED
                if tx.fraud_score is not None:
                    alert = await create_fraud_alert(db, tx, {
                        "fraud_score": tx.fraud_score,
                        "fraud_reasons": tx.fraud_reasons or [action.reason],
                        "anomaly_score": tx.anomaly_score,
                        "velocity_score": tx.velocity_score,
                    })
                    if action.action_type == FloraActionType.BLOCK:
                        existing_case_res = await db.execute(
                            select(Case).where(
                                Case.tenant_id == tx.tenant_id,
                                Case.subject_account == tx.sender_account,
                                Case.status.in_([CaseStatus.OPEN, CaseStatus.INVESTIGATING, CaseStatus.ESCALATED]),
                            ).order_by(Case.created_at.desc()).limit(1)
                        )
                        case = existing_case_res.scalar_one_or_none()
                        if not case:
                            case = Case(
                                case_number=f"FS-{datetime.utcnow().year}-{random.randint(10000, 99999)}",
                                tenant_id=tx.tenant_id,
                                title=f"Flora escalation for {tx.sender_account[:8]}***",
                                description="Flora escalated a high-risk transaction into a case.",
                                status=CaseStatus.OPEN,
                                priority=CasePriority.HIGH if action.action_type == FloraActionType.HOLD else CasePriority.CRITICAL,
                                subject_account=tx.sender_account,
                                suspect_accounts=[tx.sender_account, tx.receiver_account],
                                tags=["flora", "auto-escalation", signal.source],
                                total_amount_at_risk=tx.amount,
                                transaction_count=1,
                            )
                            db.add(case)
                            await db.flush()
                            if alert:
                                alert.case_id = case.id
                                alert.status = AlertStatus.ESCALATED
                                db.add(alert)

            await db.commit()

        await ws_manager.broadcast({
            "event": "flora_signal_processed",
            "data": {
                "source": signal.source,
                "event_type": signal.event_type,
                "risk_score": signal.risk_score,
                "action_type": action.action_type.value,
                "status": signal.status.value,
                "confidence": decision.confidence,
                "tags": decision.tags,
                "watchers": [
                    {"name": w.name, "risk_score": w.risk_score, "reasons": w.reasons}
                    for w in watcher_results
                ],
                "prechecked": bool(event.get("flora_prechecked")),
            },
        }, room="flora")

        self._last_status = "healthy"

    async def _count_since(self, db, model, hours: int, tenant_id: str | None = None) -> int:
        since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=hours)
        query = select(func.count()).select_from(model).where(model.created_at >= since)
        if tenant_id and hasattr(model, "tenant_id"):
            query = query.where(model.tenant_id == tenant_id)
        result = await db.execute(query)
        return int(result.scalar_one() or 0)

    async def resolve_policy(
        self, db, agent_id: str | None = None, device_id: str | None = None, deployment_id: str | None = None
    ) -> Optional[FloraPolicy]:
        """Resolve which policy applies to a given agent/device/deployment.

        Priority order:
        1. Group policy (via agent's groups → group.policy_id)
        2. Deployment policy (deployment.policy_id)
        3. Default policy (first active policy)
        """
        if agent_id:
            groups = (await db.execute(
                select(FloraGroup).join(FloraGroupMember).where(
                    FloraGroupMember.agent_id == agent_id,
                    FloraGroup.is_active == True,
                    FloraGroup.policy_id.isnot(None),
                )
            )).scalars().all()
            if groups:
                policy = await db.get(FloraPolicy, groups[0].policy_id)
                if policy and policy.is_active:
                    return policy

        if device_id:
            groups = (await db.execute(
                select(FloraGroup).join(FloraGroupMember).where(
                    FloraGroupMember.device_id == device_id,
                    FloraGroup.is_active == True,
                    FloraGroup.policy_id.isnot(None),
                )
            )).scalars().all()
            if groups:
                policy = await db.get(FloraPolicy, groups[0].policy_id)
                if policy and policy.is_active:
                    return policy

        if deployment_id:
            deployment = await db.get(FloraDeployment, deployment_id)
            if deployment and deployment.policy_id:
                policy = await db.get(FloraPolicy, deployment.policy_id)
                if policy and policy.is_active:
                    return policy

        default = (await db.execute(
            select(FloraPolicy).where(FloraPolicy.is_active == True).order_by(FloraPolicy.created_at.asc()).limit(1)
        )).scalar_one_or_none()
        return default

    async def count_group_members(self, db, group_id: str) -> int:
        result = await db.execute(
            select(func.count()).select_from(FloraGroupMember).where(FloraGroupMember.group_id == group_id)
        )
        return int(result.scalar_one() or 0)


flora_runtime = FloraRuntime()
