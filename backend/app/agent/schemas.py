from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from app.agent.models import AgentStatus, AgentType, TaskStatus


class AgentRegisterRequest(BaseModel):
    name: str = Field(..., max_length=128)
    agent_type: AgentType
    version: str = "1.0.0"
    ip_address: Optional[str] = None
    hostname: Optional[str] = None
    capabilities: List[str] = Field(default_factory=list)
    config: Dict[str, Any] = Field(default_factory=dict)


class AgentRegisterResponse(BaseModel):
    agent_id: str
    name: str
    api_key: str
    status: AgentStatus
    message: str


class AgentHeartbeatRequest(BaseModel):
    agent_id: str
    cpu_usage: Optional[float] = None
    memory_usage: Optional[float] = None
    tasks_queued: int = 0
    tasks_processed: int = 0
    last_task_ms: Optional[float] = None
    status_message: Optional[str] = None


class AgentResultRequest(BaseModel):
    agent_id: str
    task_id: str
    status: TaskStatus
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    processing_time_ms: Optional[float] = None


class AgentConfigResponse(BaseModel):
    agent_id: str
    config: Dict[str, Any]
    tasks_pending: List[Dict[str, Any]] = Field(default_factory=list)


class TaskDispatchRequest(BaseModel):
    task_type: str
    agent_type: Optional[AgentType] = None
    agent_id: Optional[str] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
    priority: int = 0
    transaction_id: Optional[str] = None


class AgentRead(BaseModel):
    id: str
    name: str
    agent_type: AgentType
    status: AgentStatus
    version: str
    ip_address: Optional[str] = None
    hostname: Optional[str] = None
    capabilities: List[Any] = []
    config: Dict[str, Any] = {}
    last_heartbeat: Optional[datetime] = None
    task_count: int = 0
    success_count: int = 0
    error_count: int = 0
    avg_processing_ms: float = 0.0
    is_active: bool = True
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AgentTaskRead(BaseModel):
    id: str
    agent_id: str
    task_type: str
    status: TaskStatus
    priority: int = 0
    payload: Dict[str, Any] = {}
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    processing_time_ms: Optional[float] = None
    transaction_id: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ManagerStatus(BaseModel):
    total_agents: int
    online_agents: int
    busy_agents: int
    offline_agents: int
    error_agents: int
    total_tasks: int
    pending_tasks: int
    in_progress_tasks: int
    completed_tasks: int
    failed_tasks: int
    avg_processing_ms: float
    agents_by_type: Dict[str, int]
    recent_activity: List[Dict[str, Any]] = []
