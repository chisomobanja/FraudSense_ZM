import enum
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Float, Integer, Boolean, DateTime, Text, Enum, JSON, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class AgentStatus(str, enum.Enum):
    OFFLINE = "offline"
    ONLINE = "online"
    BUSY = "busy"
    ERROR = "error"
    DECOMMISSIONED = "decommissioned"


class AgentType(str, enum.Enum):
    VELOCITY = "velocity"
    GRAPH = "graph"
    BEHAVIORAL = "behavioral"
    XGBOOST = "xgboost"
    ANOMALY = "anomaly"
    IMPOSSIBLE_TRAVEL = "impossible_travel"
    CASH_OUT = "cash_out"
    MERCHANT_COLLUSION = "merchant_collusion"
    TEMPORAL = "temporal"
    AUTOENCODER = "autoencoder"
    COMMUNITY = "community"
    GENERAL = "general"


class TaskStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"


class Agent(Base):
    __tablename__ = "agents"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(128), nullable=False)
    agent_type = Column(Enum(AgentType), nullable=False, index=True)
    status = Column(Enum(AgentStatus), default=AgentStatus.OFFLINE, index=True)
    version = Column(String(32), default="1.0.0")
    ip_address = Column(String(45))
    hostname = Column(String(255))
    capabilities = Column(JSON, default=list)
    config = Column(JSON, default=dict)
    last_heartbeat = Column(DateTime, nullable=True)
    task_count = Column(Integer, default=0)
    success_count = Column(Integer, default=0)
    error_count = Column(Integer, default=0)
    avg_processing_ms = Column(Float, default=0.0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    tasks = relationship("AgentTask", back_populates="agent", lazy="dynamic")
    heartbeats = relationship("AgentHeartbeat", back_populates="agent", lazy="dynamic")

    def __repr__(self):
        return f"<Agent {self.name} ({self.agent_type.value}) - {self.status.value}>"


class AgentTask(Base):
    __tablename__ = "agent_tasks"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id = Column(String(36), ForeignKey("agents.id"), nullable=False, index=True)
    task_type = Column(String(64), nullable=False, index=True)
    status = Column(Enum(TaskStatus), default=TaskStatus.PENDING, index=True)
    priority = Column(Integer, default=0)
    payload = Column(JSON, default=dict)
    result = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    processing_time_ms = Column(Float, nullable=True)
    transaction_id = Column(String(36), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    agent = relationship("Agent", back_populates="tasks")

    def __repr__(self):
        return f"<AgentTask {self.id[:8]} {self.task_type} - {self.status.value}>"


class AgentHeartbeat(Base):
    __tablename__ = "agent_heartbeats"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id = Column(String(36), ForeignKey("agents.id"), nullable=False, index=True)
    cpu_usage = Column(Float, nullable=True)
    memory_usage = Column(Float, nullable=True)
    tasks_queued = Column(Integer, default=0)
    tasks_processed = Column(Integer, default=0)
    last_task_ms = Column(Float, nullable=True)
    status_message = Column(String(255), nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)

    agent = relationship("Agent", back_populates="heartbeats")
