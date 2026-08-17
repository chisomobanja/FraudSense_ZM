from datetime import datetime
from typing import Optional, List, Dict, Any

from pydantic import BaseModel, Field


class FloraPolicyVersionRead(BaseModel):
    id: str
    version_tag: str
    rules: Dict[str, Any]
    thresholds: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class FloraPolicyRead(BaseModel):
    id: str
    tenant_id: Optional[str] = None
    name: str
    description: Optional[str] = None
    active_version_id: Optional[str] = None
    scope: Optional[Dict[str, Any]] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    versions: List[FloraPolicyVersionRead] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class FloraPolicyCreate(BaseModel):
    tenant_id: Optional[str] = None
    name: str
    description: Optional[str] = None
    scope: Optional[Dict[str, Any]] = None
    initial_rules: Dict[str, Any]
    thresholds: Optional[Dict[str, Any]] = None


class FloraPolicyUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    scope: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None


class FloraPolicyVersionCreate(BaseModel):
    version_tag: str
    rules: Dict[str, Any]
    thresholds: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None


class FloraDeploymentRead(BaseModel):
    id: str
    tenant_id: Optional[str] = None
    name: str
    deployment_type: str
    status: str
    policy_id: Optional[str] = None
    model_bundle: Optional[Dict[str, Any]] = None
    config: Optional[Dict[str, Any]] = None
    last_seen_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class FloraEnrollmentTokenRead(BaseModel):
    id: str
    tenant_id: Optional[str] = None
    deployment_id: Optional[str] = None
    token: str
    label: str
    status: str
    expires_at: Optional[datetime] = None
    max_uses: int = 1
    use_count: int = 0
    revoked_reason: Optional[str] = None
    created_by: Optional[str] = None
    enrollment_metadata: Optional[Dict[str, Any]] = None
    redeemed_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class FloraEnrollmentTokenCreate(BaseModel):
    tenant_id: Optional[str] = None
    deployment_id: Optional[str] = None
    label: str
    max_uses: int = 1
    expires_at: Optional[datetime] = None
    metadata: Optional[Dict[str, Any]] = None


class FloraEnrollmentTokenRedeem(BaseModel):
    token: str
    name: str
    agent_type: str
    version: Optional[str] = None
    capabilities: Optional[List[str]] = None
    config: Optional[Dict[str, Any]] = None
    deployment_id: Optional[str] = None


class FloraAgentRead(BaseModel):
    id: str
    tenant_id: Optional[str] = None
    deployment_id: Optional[str] = None
    device_id: Optional[str] = None
    agent_key: str
    name: str
    agent_type: str
    status: str
    version: Optional[str] = None
    capabilities: Optional[List[str]] = None
    config: Optional[Dict[str, Any]] = None
    health_score: float
    has_auth_token: bool = False
    last_heartbeat_at: Optional[datetime] = None
    last_secret_rotated_at: Optional[datetime] = None
    enrollment_token_id: Optional[str] = None
    enrolled_at: Optional[datetime] = None
    disconnected_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @classmethod
    def from_orm_with_auth(cls, agent) -> "FloraAgentRead":
        return cls(
            id=agent.id,
            tenant_id=agent.tenant_id,
            deployment_id=agent.deployment_id,
            device_id=agent.device_id,
            agent_key=agent.agent_key,
            name=agent.name,
            agent_type=agent.agent_type,
            status=agent.status.value if hasattr(agent.status, "value") else agent.status,
            version=agent.version,
            capabilities=agent.capabilities,
            config=agent.config,
            health_score=agent.health_score,
            has_auth_token=agent.agent_auth_token is not None,
            last_heartbeat_at=agent.last_heartbeat_at,
            last_secret_rotated_at=agent.last_secret_rotated_at,
            enrollment_token_id=agent.enrollment_token_id,
            enrolled_at=agent.enrolled_at,
            disconnected_at=agent.disconnected_at,
            created_at=agent.created_at,
            updated_at=agent.updated_at,
        )


class FloraAgentHeartbeatCreate(BaseModel):
    status: str
    health_score: float = 0.0
    details: Optional[Dict[str, Any]] = None


class FloraSignalCreate(BaseModel):
    source: str
    event_type: str
    correlation_id: Optional[str] = None
    payload: Dict[str, Any]
    risk_score: float = 0.0
    deployment_id: Optional[str] = None
    agent_id: Optional[str] = None
    tenant_id: Optional[str] = None


class FloraSignalRead(BaseModel):
    id: str
    tenant_id: Optional[str] = None
    deployment_id: Optional[str] = None
    agent_id: Optional[str] = None
    source: str
    event_type: str
    correlation_id: Optional[str] = None
    payload: Dict[str, Any]
    risk_score: float
    status: str
    created_at: datetime
    processed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class FloraActionRead(BaseModel):
    id: str
    signal_id: Optional[str] = None
    tenant_id: Optional[str] = None
    action_type: str
    status: str
    reason: Optional[str] = None
    target: Optional[Dict[str, Any]] = None
    action_metadata: Optional[Dict[str, Any]] = None
    executed_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class FloraAuditRead(BaseModel):
    id: str
    action_id: str
    actor: str
    status: str
    message: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class FloraDashboard(BaseModel):
    status: str
    deployments: List[FloraDeploymentRead]
    agents: List[FloraAgentRead]
    devices: List["FloraDeviceRead"] = Field(default_factory=list)
    groups: List["FloraGroupRead"] = Field(default_factory=list)
    policies: List[FloraPolicyRead]
    recent_signals: List[FloraSignalRead]
    recent_actions: List[FloraActionRead]
    recent_audits: List[FloraAuditRead]
    counters: Dict[str, int]


class FloraAgentRegister(BaseModel):
    tenant_id: Optional[str] = None
    deployment_id: Optional[str] = None
    name: str
    agent_type: str
    version: Optional[str] = None
    capabilities: Optional[List[str]] = None
    config: Optional[Dict[str, Any]] = None
    enrollment_token: Optional[str] = None


class FloraAgentRegisterResponse(BaseModel):
    id: str
    agent_key: str
    agent_secret: Optional[str] = None
    agent_auth_token: Optional[str] = None
    status: str
    message: str
    installer_hint: Optional[str] = None


class FloraAgentAuthResponse(BaseModel):
    agent_key: str
    agent_auth_token: str
    tenant_id: Optional[str] = None
    status: str


class FloraEnrollmentRevokeRequest(BaseModel):
    reason: Optional[str] = None


class FloraEnrollmentAuditRead(BaseModel):
    id: str
    enrollment_token_id: str
    action: str
    actor: str
    message: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class FloraAgentSecretRotateResponse(BaseModel):
    agent_key: str
    new_agent_secret: str
    new_agent_auth_token: str
    message: str


class FloraAgentAuthRequest(BaseModel):
    agent_key: str
    agent_secret: str


class FloraDeviceRead(BaseModel):
    id: str
    tenant_id: Optional[str] = None
    device_name: str
    device_type: str
    os: Optional[str] = None
    os_version: Optional[str] = None
    hardware_info: Optional[Dict[str, Any]] = None
    ip_address: Optional[str] = None
    last_location: Optional[str] = None
    public_key: Optional[str] = None
    is_active: bool
    registered_at: datetime
    last_seen_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class FloraDeviceCreate(BaseModel):
    device_name: str
    device_type: str = "desktop"
    os: Optional[str] = None
    os_version: Optional[str] = None
    hardware_info: Optional[Dict[str, Any]] = None
    ip_address: Optional[str] = None
    last_location: Optional[str] = None
    public_key: Optional[str] = None


class FloraDeviceUpdate(BaseModel):
    device_name: Optional[str] = None
    device_type: Optional[str] = None
    os: Optional[str] = None
    os_version: Optional[str] = None
    hardware_info: Optional[Dict[str, Any]] = None
    ip_address: Optional[str] = None
    last_location: Optional[str] = None
    is_active: Optional[bool] = None


class FloraDeviceHeartbeatRead(BaseModel):
    id: str
    agent_id: str
    status: str
    health_score: float
    details: Optional[Dict[str, Any]] = None
    observed_at: datetime

    model_config = {"from_attributes": True}


class FloraGroupRead(BaseModel):
    id: str
    tenant_id: Optional[str] = None
    name: str
    description: Optional[str] = None
    policy_id: Optional[str] = None
    is_active: bool
    member_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class FloraGroupCreate(BaseModel):
    name: str
    description: Optional[str] = None


class FloraGroupUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class FloraGroupMemberRead(BaseModel):
    id: str
    group_id: str
    agent_id: Optional[str] = None
    device_id: Optional[str] = None
    added_at: datetime

    model_config = {"from_attributes": True}


class FloraGroupMemberCreate(BaseModel):
    agent_id: Optional[str] = None
    device_id: Optional[str] = None


class FloraGroupPolicyAssign(BaseModel):
    policy_id: str


FloraDashboard.model_rebuild()
