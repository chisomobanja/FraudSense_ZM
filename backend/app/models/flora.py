import uuid
from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import String, DateTime, Float, Enum, ForeignKey, JSON, Text, Boolean, Integer, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class FloraEnrollmentAuditAction(str, PyEnum):
    CREATED = "created"
    REDEEMED = "redeemed"
    REVOKED = "revoked"
    EXPIRED = "expired"
    REACTIVATED = "reactivated"


class FloraDeploymentType(str, PyEnum):
    NORMAL = "normal"
    EXTENSION = "extension"
    API = "api"
    EMBEDDED = "embedded"
    AGENT = "agent"


class FloraDeploymentStatus(str, PyEnum):
    ACTIVE = "active"
    DEGRADED = "degraded"
    INACTIVE = "inactive"


class FloraEnrollmentStatus(str, PyEnum):
    ACTIVE = "active"
    REVOKED = "revoked"
    EXPIRED = "expired"


class FloraAgentStatus(str, PyEnum):
    ONLINE = "online"
    OFFLINE = "offline"
    DEGRADED = "degraded"


class FloraSignalStatus(str, PyEnum):
    RECEIVED = "received"
    PROCESSED = "processed"
    ESCALATED = "escalated"
    DISMISSED = "dismissed"


class FloraActionType(str, PyEnum):
    ALLOW = "allow"
    REVIEW = "review"
    HOLD = "hold"
    BLOCK = "block"
    ENRICH = "enrich"
    ALERT = "alert"
    ESCALATE = "escalate"


class FloraActionStatus(str, PyEnum):
    PENDING = "pending"
    APPROVED = "approved"
    EXECUTED = "executed"
    REJECTED = "rejected"
    FAILED = "failed"


class FloraDeviceType(str, PyEnum):
    DESKTOP = "desktop"
    MOBILE = "mobile"
    SERVER = "server"
    EDGE = "edge"
    POS = "pos"
    ATM = "atm"


class FloraPolicy(Base):
    __tablename__ = "flora_policies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    active_version_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    scope: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    versions: Mapped[list["FloraPolicyVersion"]] = relationship("FloraPolicyVersion", back_populates="policy")


class FloraDevice(Base):
    __tablename__ = "flora_devices"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    device_name: Mapped[str] = mapped_column(String(200), nullable=False)
    device_type: Mapped[FloraDeviceType] = mapped_column(
        Enum(FloraDeviceType, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=FloraDeviceType.DESKTOP,
    )
    os: Mapped[str | None] = mapped_column(String(100), nullable=True)
    os_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    hardware_info: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    last_location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    public_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    registered_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    agents: Mapped[list["FloraAgent"]] = relationship("FloraAgent", back_populates="device")


class FloraGroup(Base):
    __tablename__ = "flora_groups"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    policy_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("flora_policies.id"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    members: Mapped[list["FloraGroupMember"]] = relationship("FloraGroupMember", back_populates="group")


class FloraGroupMember(Base):
    __tablename__ = "flora_group_members"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    group_id: Mapped[str] = mapped_column(String(36), ForeignKey("flora_groups.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("flora_agents.id", ondelete="SET NULL"), nullable=True, index=True)
    device_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("flora_devices.id", ondelete="SET NULL"), nullable=True, index=True)
    added_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    group: Mapped["FloraGroup"] = relationship("FloraGroup", back_populates="members")


class FloraPolicyVersion(Base):
    __tablename__ = "flora_policy_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    policy_id: Mapped[str] = mapped_column(String(36), ForeignKey("flora_policies.id", ondelete="CASCADE"), nullable=False, index=True)
    version_tag: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    rules: Mapped[dict] = mapped_column(JSON, nullable=False)
    thresholds: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    policy: Mapped["FloraPolicy"] = relationship("FloraPolicy", back_populates="versions")


class FloraDeployment(Base):
    __tablename__ = "flora_deployments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    deployment_type: Mapped[FloraDeploymentType] = mapped_column(
        Enum(FloraDeploymentType, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        index=True,
    )
    status: Mapped[FloraDeploymentStatus] = mapped_column(
        Enum(FloraDeploymentStatus, values_callable=lambda x: [e.value for e in x]),
        default=FloraDeploymentStatus.ACTIVE,
    )
    policy_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("flora_policies.id"), nullable=True)
    model_bundle: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class FloraEnrollmentToken(Base):
    __tablename__ = "flora_enrollment_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    deployment_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("flora_deployments.id"), nullable=True, index=True)
    token: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[FloraEnrollmentStatus] = mapped_column(
        Enum(FloraEnrollmentStatus, values_callable=lambda x: [e.value for e in x]),
        default=FloraEnrollmentStatus.ACTIVE,
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    max_uses: Mapped[int] = mapped_column(Integer, default=1)
    use_count: Mapped[int] = mapped_column(Integer, default=0)
    revoked_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    enrollment_metadata: Mapped[dict | None] = mapped_column("metadata", JSON, nullable=True)
    redeemed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    audits: Mapped[list["FloraEnrollmentAudit"]] = relationship("FloraEnrollmentAudit", back_populates="enrollment_token")


class FloraAgent(Base):
    __tablename__ = "flora_agents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    deployment_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("flora_deployments.id"), nullable=True, index=True)
    device_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("flora_devices.id"), nullable=True, index=True)
    agent_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    agent_secret_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    agent_auth_token: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)
    last_secret_rotated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    agent_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    status: Mapped[FloraAgentStatus] = mapped_column(
        Enum(FloraAgentStatus, values_callable=lambda x: [e.value for e in x]),
        default=FloraAgentStatus.OFFLINE,
    )
    version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    capabilities: Mapped[list | None] = mapped_column(JSON, nullable=True)
    config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    health_score: Mapped[float] = mapped_column(Float, default=0.0)
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    enrollment_token_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("flora_enrollment_tokens.id"), nullable=True, index=True)
    enrolled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    disconnected_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    heartbeats: Mapped[list["FloraAgentHeartbeat"]] = relationship("FloraAgentHeartbeat", back_populates="agent")
    device: Mapped["FloraDevice | None"] = relationship("FloraDevice", back_populates="agents")


class FloraAgentHeartbeat(Base):
    __tablename__ = "flora_agent_heartbeats"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id: Mapped[str] = mapped_column(String(36), ForeignKey("flora_agents.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[FloraAgentStatus] = mapped_column(
        Enum(FloraAgentStatus, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
    )
    health_score: Mapped[float] = mapped_column(Float, default=0.0)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)

    agent: Mapped["FloraAgent"] = relationship("FloraAgent", back_populates="heartbeats")


class FloraSignal(Base):
    __tablename__ = "flora_signals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    deployment_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    agent_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    source: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    correlation_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[FloraSignalStatus] = mapped_column(
        Enum(FloraSignalStatus, values_callable=lambda x: [e.value for e in x]),
        default=FloraSignalStatus.RECEIVED,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class FloraAction(Base):
    __tablename__ = "flora_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    signal_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("flora_signals.id"), nullable=True, index=True)
    tenant_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    action_type: Mapped[FloraActionType] = mapped_column(
        Enum(FloraActionType, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        index=True,
    )
    status: Mapped[FloraActionStatus] = mapped_column(
        Enum(FloraActionStatus, values_callable=lambda x: [e.value for e in x]),
        default=FloraActionStatus.PENDING,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    target: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    action_metadata: Mapped[dict | None] = mapped_column("metadata", JSON, nullable=True)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)


class FloraActionAudit(Base):
    __tablename__ = "flora_action_audits"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    action_id: Mapped[str] = mapped_column(String(36), ForeignKey("flora_actions.id", ondelete="CASCADE"), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)


class FloraEnrollmentAudit(Base):
    __tablename__ = "flora_enrollment_audits"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    enrollment_token_id: Mapped[str] = mapped_column(String(36), ForeignKey("flora_enrollment_tokens.id", ondelete="CASCADE"), nullable=False, index=True)
    action: Mapped[FloraEnrollmentAuditAction] = mapped_column(
        Enum(FloraEnrollmentAuditAction, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
    )
    actor: Mapped[str] = mapped_column(String(100), nullable=False)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)

    enrollment_token: Mapped["FloraEnrollmentToken"] = relationship("FloraEnrollmentToken", back_populates="audits")
