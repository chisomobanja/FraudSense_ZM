import json
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set

import structlog
from sqlalchemy import select, desc, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.models import Agent, AgentHeartbeat, AgentTask, AgentStatus, AgentType, TaskStatus
from app.core.websocket import ws_manager

logger = structlog.get_logger()


class AgentManager:
    """
    Fraud Manager (Boss) — central orchestrator for distributed fraud detection agents.

    Responsibilities:
      - Agent registration & lifecycle management
      - Heartbeat monitoring (auto-declares OFFLINE after timeout)
      - Task dispatch to appropriate agents
      - Result aggregation & callback
      - Config distribution to agents
      - Dashboard/status reporting
    """

    HEARTBEAT_TIMEOUT_SECONDS = 60
    PENDING_TASK_TIMEOUT_MINUTES = 10

    def __init__(self):
        self._loaded = False

    async def ensure_loaded(self, db: AsyncSession) -> None:
        if not self._loaded:
            await self._check_stale_agents(db)
            self._loaded = True

    async def _check_stale_agents(self, db: AsyncSession) -> None:
        cutoff = datetime.utcnow() - timedelta(seconds=self.HEARTBEAT_TIMEOUT_SECONDS)
        result = await db.execute(
            select(Agent).where(
                Agent.is_active == True,
                Agent.status.in_([AgentStatus.ONLINE, AgentStatus.BUSY]),
                Agent.last_heartbeat < cutoff,
            )
        )
        stale = result.scalars().all()
        for agent in stale:
            agent.status = AgentStatus.OFFLINE
            logger.warning("agent_declared_offline", agent_id=agent.id, name=agent.name, last_heartbeat=str(agent.last_heartbeat))
        if stale:
            await db.flush()

    async def register_agent(
        self, db: AsyncSession, name: str, agent_type: AgentType,
        version: str = "1.0.0", ip_address: Optional[str] = None,
        hostname: Optional[str] = None, capabilities: Optional[List[str]] = None,
        config: Optional[Dict[str, Any]] = None,
    ) -> Agent:
        existing = await db.execute(
            select(Agent).where(Agent.name == name, Agent.is_active == True)
        )
        agent = existing.scalar_one_or_none()
        if agent:
            agent.status = AgentStatus.ONLINE
            agent.version = version
            agent.ip_address = ip_address or agent.ip_address
            agent.hostname = hostname or agent.hostname
            agent.capabilities = capabilities or agent.capabilities
            agent.config = config or agent.config
            agent.last_heartbeat = datetime.utcnow()
            logger.info("agent_reconnected", agent_id=agent.id, name=name)
        else:
            agent = Agent(
                id=str(uuid.uuid4()),
                name=name,
                agent_type=agent_type,
                status=AgentStatus.ONLINE,
                version=version,
                ip_address=ip_address,
                hostname=hostname,
                capabilities=capabilities or [],
                config=config or {},
                last_heartbeat=datetime.utcnow(),
            )
            db.add(agent)
            logger.info("agent_registered", agent_id=agent.id, name=name, type=agent_type.value)

        await db.flush()
        await ws_manager.broadcast({
            "event": "agent_status",
            "data": {"agent_id": agent.id, "name": agent.name, "status": agent.status.value},
        })
        return agent

    async def process_heartbeat(
        self, db: AsyncSession, agent_id: str,
        cpu_usage: Optional[float] = None, memory_usage: Optional[float] = None,
        tasks_queued: int = 0, tasks_processed: int = 0,
        last_task_ms: Optional[float] = None, status_message: Optional[str] = None,
    ) -> Optional[Agent]:
        agent = await self._get_agent(db, agent_id)
        if not agent:
            return None

        agent.last_heartbeat = datetime.utcnow()
        agent.status = AgentStatus.ONLINE if tasks_queued == 0 else AgentStatus.BUSY

        heartbeat = AgentHeartbeat(
            agent_id=agent_id,
            cpu_usage=cpu_usage,
            memory_usage=memory_usage,
            tasks_queued=tasks_queued,
            tasks_processed=tasks_processed,
            last_task_ms=last_task_ms,
            status_message=status_message,
        )
        db.add(heartbeat)
        await db.flush()
        return agent

    async def submit_result(
        self, db: AsyncSession, agent_id: str, task_id: str,
        status: TaskStatus, result: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None, processing_time_ms: Optional[float] = None,
    ) -> Optional[AgentTask]:
        agent = await self._get_agent(db, agent_id)
        if not agent:
            return None

        task = await db.execute(select(AgentTask).where(AgentTask.id == task_id))
        task = task.scalar_one_or_none()
        if not task:
            logger.error("task_not_found", task_id=task_id, agent_id=agent_id)
            return None

        task.status = status
        task.result = result
        task.error_message = error_message
        task.processing_time_ms = processing_time_ms
        task.completed_at = datetime.utcnow()

        agent.task_count += 1
        if status == TaskStatus.COMPLETED:
            agent.success_count += 1
        elif status == TaskStatus.FAILED:
            agent.error_count += 1

        if processing_time_ms:
            old_avg = agent.avg_processing_ms or 0
            agent.avg_processing_ms = (old_avg * (agent.task_count - 1) + processing_time_ms) / agent.task_count

        await db.flush()

        await ws_manager.broadcast({
            "event": "task_result",
            "data": {
                "task_id": task_id,
                "agent_id": agent_id,
                "task_type": task.task_type,
                "status": status.value,
                "processing_time_ms": processing_time_ms,
            },
        })

        return task

    async def dispatch_task(
        self, db: AsyncSession, task_type: str,
        payload: Dict[str, Any], agent_type: Optional[AgentType] = None,
        agent_id: Optional[str] = None, priority: int = 0,
        transaction_id: Optional[str] = None,
    ) -> Optional[AgentTask]:
        target_agent = None
        if agent_id:
            target_agent = await self._get_agent(db, agent_id)
        elif agent_type:
            result = await db.execute(
                select(Agent).where(
                    Agent.agent_type == agent_type,
                    Agent.is_active == True,
                    Agent.status.in_([AgentStatus.ONLINE, AgentStatus.BUSY]),
                ).order_by(Agent.task_count.asc()).limit(1)
            )
            target_agent = result.scalar_one_or_none()

        if not target_agent:
            logger.warning("no_agent_available", task_type=task_type, agent_type=agent_type)
            return None

        task = AgentTask(
            id=str(uuid.uuid4()),
            agent_id=target_agent.id,
            task_type=task_type,
            status=TaskStatus.PENDING,
            priority=priority,
            payload=payload,
            transaction_id=transaction_id,
        )
        db.add(task)
        await db.flush()

        await ws_manager.broadcast({
            "event": "task_dispatched",
            "data": {
                "task_id": task.id,
                "agent_id": target_agent.id,
                "agent_name": target_agent.name,
                "task_type": task_type,
            },
        })

        return task

    async def get_agent(self, db: AsyncSession, agent_id: str) -> Optional[Agent]:
        return await self._get_agent(db, agent_id)

    async def _get_agent(self, db: AsyncSession, agent_id: str) -> Optional[Agent]:
        result = await db.execute(select(Agent).where(Agent.id == agent_id, Agent.is_active == True))
        return result.scalar_one_or_none()

    async def list_agents(
        self, db: AsyncSession, status: Optional[AgentStatus] = None,
        agent_type: Optional[AgentType] = None, skip: int = 0, limit: int = 100,
    ) -> List[Agent]:
        q = select(Agent).where(Agent.is_active == True)
        if status:
            q = q.where(Agent.status == status)
        if agent_type:
            q = q.where(Agent.agent_type == agent_type)
        q = q.order_by(Agent.created_at.desc()).offset(skip).limit(limit)
        result = await db.execute(q)
        return result.scalars().all()

    async def update_agent_config(
        self, db: AsyncSession, agent_id: str, config: Dict[str, Any]
    ) -> Optional[Agent]:
        agent = await self._get_agent(db, agent_id)
        if not agent:
            return None
        agent.config = {**agent.config, **config}
        await db.flush()
        return agent

    async def decommission_agent(self, db: AsyncSession, agent_id: str) -> bool:
        agent = await self._get_agent(db, agent_id)
        if not agent:
            return False
        agent.is_active = False
        agent.status = AgentStatus.DECOMMISSIONED
        await db.flush()
        return True

    async def get_pending_tasks_for_agent(
        self, db: AsyncSession, agent_id: str, limit: int = 10
    ) -> List[AgentTask]:
        result = await db.execute(
            select(AgentTask).where(
                AgentTask.agent_id == agent_id,
                AgentTask.status == TaskStatus.PENDING,
            ).order_by(AgentTask.priority.desc(), AgentTask.created_at.asc()).limit(limit)
        )
        return result.scalars().all()

    async def claim_task(self, db: AsyncSession, task_id: str, agent_id: str) -> Optional[AgentTask]:
        result = await db.execute(
            select(AgentTask).where(
                AgentTask.id == task_id,
                AgentTask.agent_id == agent_id,
                AgentTask.status == TaskStatus.PENDING,
            )
        )
        task = result.scalar_one_or_none()
        if not task:
            return None
        task.status = TaskStatus.IN_PROGRESS
        task.started_at = datetime.utcnow()
        await db.flush()
        return task

    async def get_manager_status(self, db: AsyncSession) -> Dict[str, Any]:
        agents = await db.execute(select(Agent).where(Agent.is_active == True))
        all_agents = agents.scalars().all()

        tasks = await db.execute(select(AgentTask))
        all_tasks = tasks.scalars().all()

        online = sum(1 for a in all_agents if a.status == AgentStatus.ONLINE)
        busy = sum(1 for a in all_agents if a.status == AgentStatus.BUSY)
        offline = sum(1 for a in all_agents if a.status == AgentStatus.OFFLINE)
        error = sum(1 for a in all_agents if a.status == AgentStatus.ERROR)

        pending = sum(1 for t in all_tasks if t.status == TaskStatus.PENDING)
        in_progress = sum(1 for t in all_tasks if t.status == TaskStatus.IN_PROGRESS)
        completed = sum(1 for t in all_tasks if t.status == TaskStatus.COMPLETED)
        failed = sum(1 for t in all_tasks if t.status == TaskStatus.FAILED)

        agents_by_type: Dict[str, int] = {}
        for a in all_agents:
            agents_by_type[a.agent_type.value] = agents_by_type.get(a.agent_type.value, 0) + 1

        completed_tasks = [t for t in all_tasks if t.status == TaskStatus.COMPLETED and t.processing_time_ms]
        avg_ms = 0.0
        if completed_tasks:
            avg_ms = sum(t.processing_time_ms or 0 for t in completed_tasks) / len(completed_tasks)

        recent_result = await db.execute(
            select(AgentTask).order_by(AgentTask.created_at.desc()).limit(10)
        )
        recent = recent_result.scalars().all()
        recent_activity = [
            {"task_id": t.id[:8], "task_type": t.task_type, "status": t.status.value, "created_at": str(t.created_at)}
            for t in recent
        ]

        return {
            "total_agents": len(all_agents),
            "online_agents": online,
            "busy_agents": busy,
            "offline_agents": offline,
            "error_agents": error,
            "total_tasks": len(all_tasks),
            "pending_tasks": pending,
            "in_progress_tasks": in_progress,
            "completed_tasks": completed,
            "failed_tasks": failed,
            "avg_processing_ms": round(avg_ms, 2),
            "agents_by_type": agents_by_type,
            "recent_activity": recent_activity,
        }


agent_manager = AgentManager()
