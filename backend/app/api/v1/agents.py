import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional

from app.database import get_db
from app.models.user import User
from app.core.auth import get_current_user
from app.agent.manager import agent_manager
from app.agent.models import Agent, AgentType, AgentStatus, TaskStatus
from app.agent.schemas import (
    AgentRegisterRequest,
    AgentRegisterResponse,
    AgentHeartbeatRequest,
    AgentResultRequest,
    AgentRead,
    AgentTaskRead,
    ManagerStatus,
    TaskDispatchRequest,
)
from app.agent.models import AgentTask

router = APIRouter(prefix="/agents", tags=["Agent Manager"])
logger = structlog.get_logger()


@router.post("/register")
async def register_agent(
    payload: AgentRegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    agent = await agent_manager.register_agent(
        db=db,
        name=payload.name,
        agent_type=payload.agent_type,
        version=payload.version,
        ip_address=payload.ip_address,
        hostname=payload.hostname,
        capabilities=payload.capabilities,
        config=payload.config,
    )
    return AgentRegisterResponse(
        agent_id=agent.id,
        name=agent.name,
        api_key=f"fsk_{agent.id[:16]}",
        status=agent.status,
        message="Agent registered successfully",
    )


@router.post("/heartbeat")
async def agent_heartbeat(
    payload: AgentHeartbeatRequest,
    db: AsyncSession = Depends(get_db),
):
    agent = await agent_manager.process_heartbeat(
        db=db,
        agent_id=payload.agent_id,
        cpu_usage=payload.cpu_usage,
        memory_usage=payload.memory_usage,
        tasks_queued=payload.tasks_queued,
        tasks_processed=payload.tasks_processed,
        last_task_ms=payload.last_task_ms,
        status_message=payload.status_message,
    )
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return {"status": "ok", "agent_status": agent.status.value}


@router.post("/result")
async def agent_result(
    payload: AgentResultRequest,
    db: AsyncSession = Depends(get_db),
):
    task = await agent_manager.submit_result(
        db=db,
        agent_id=payload.agent_id,
        task_id=payload.task_id,
        status=payload.status,
        result=payload.result,
        error_message=payload.error_message,
        processing_time_ms=payload.processing_time_ms,
    )
    if not task:
        raise HTTPException(status_code=404, detail="Agent or task not found")
    return {"status": "ok", "task_status": task.status.value}


@router.get("", response_model=List[AgentRead])
async def list_agents(
    status_filter: Optional[AgentStatus] = Query(None, alias="status"),
    agent_type: Optional[AgentType] = Query(None, alias="type"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    agents = await agent_manager.list_agents(
        db=db, status=status_filter, agent_type=agent_type, skip=skip, limit=limit
    )
    return agents


@router.get("/manager/status", response_model=ManagerStatus)
async def manager_status(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await agent_manager.get_manager_status(db)


@router.get("/{agent_id}", response_model=AgentRead)
async def get_agent(
    agent_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    agent = await agent_manager.get_agent(db, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agent


@router.get("/{agent_id}/tasks", response_model=List[AgentTaskRead])
async def get_agent_tasks(
    agent_id: str,
    status_filter: Optional[TaskStatus] = Query(None, alias="status"),
    limit: int = Query(50, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    agent = await agent_manager.get_agent(db, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    from sqlalchemy import select
    q = select(AgentTask).where(AgentTask.agent_id == agent_id)
    if status_filter:
        q = q.where(AgentTask.status == status_filter)
    from sqlalchemy import desc
    q = q.order_by(desc(AgentTask.created_at)).limit(limit)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/{agent_id}/tasks/pending")
async def get_pending_tasks(
    agent_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Agent polling endpoint — returns pending tasks for this agent."""
    agent = await agent_manager.get_agent(db, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    tasks = await agent_manager.get_pending_tasks_for_agent(db, agent_id)
    return {
        "agent_id": agent_id,
        "tasks": [
            {
                "id": t.id,
                "task_type": t.task_type,
                "payload": t.payload,
                "priority": t.priority,
                "transaction_id": t.transaction_id,
                "created_at": str(t.created_at),
            }
            for t in tasks
        ],
    }


@router.post("/{agent_id}/claim")
async def claim_task(
    agent_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
):
    """Agent claims a pending task for execution."""
    task_id = body.get("task_id")
    if not task_id:
        raise HTTPException(status_code=400, detail="task_id required")
    task = await agent_manager.claim_task(db, task_id, agent_id)
    if not task:
        raise HTTPException(status_code=409, detail="Task not available or already claimed")
    return {"status": "ok", "task_id": task.id, "task_type": task.task_type, "payload": task.payload}


@router.post("/dispatch")
async def dispatch_task(
    payload: TaskDispatchRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = await agent_manager.dispatch_task(
        db=db,
        task_type=payload.task_type,
        payload=payload.payload,
        agent_type=payload.agent_type,
        agent_id=payload.agent_id,
        priority=payload.priority,
        transaction_id=payload.transaction_id,
    )
    if not task:
        raise HTTPException(status_code=503, detail="No suitable agent available")
    return {"task_id": task.id, "agent_id": task.agent_id, "status": task.status.value}


@router.post("/{agent_id}/config")
async def update_agent_config(
    agent_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    config = body.get("config", {})
    agent = await agent_manager.update_agent_config(db, agent_id, config)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return {"status": "ok", "agent_id": agent.id, "config": agent.config}


@router.delete("/{agent_id}")
async def decommission_agent(
    agent_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    success = await agent_manager.decommission_agent(db, agent_id)
    if not success:
        raise HTTPException(status_code=404, detail="Agent not found")
    return {"status": "ok", "message": "Agent decommissioned"}
