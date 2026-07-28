import secrets
from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, desc, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user, require_admin
from app.database import get_db
from app.models.flora import (
    FloraAction,
    FloraActionAudit,
    FloraActionStatus,
    FloraAgent,
    FloraAgentHeartbeat,
    FloraAgentStatus,
    FloraDeployment,
    FloraEnrollmentStatus,
    FloraEnrollmentToken,
    FloraPolicy,
    FloraPolicyVersion,
    FloraSignal,
)
from app.models.user import User
from app.models.transaction import Transaction
from app.schemas.flora import (
    FloraAgentRegister,
    FloraAgentRegisterResponse,
    FloraAgentHeartbeatCreate,
    FloraPolicyCreate,
    FloraPolicyUpdate,
    FloraPolicyVersionCreate,
    FloraPolicyVersionRead,
    FloraDashboard,
    FloraDeploymentRead,
    FloraEnrollmentTokenCreate,
    FloraEnrollmentTokenRead,
    FloraEnrollmentTokenRedeem,
    FloraPolicyRead,
    FloraSignalCreate,
    FloraSignalRead,
    FloraActionRead,
    FloraAuditRead,
    FloraAgentRead,
)
from app.flora.runtime import flora_runtime

router = APIRouter(prefix="/flora", tags=["Flora"])


def _installer_hint(token: str) -> str:
    return (
        "Install Flora agent with this enrollment token, then POST to /api/v1/flora/agents/register "
        f"using enrollment_token={token}."
    )


@router.get("/status", response_model=FloraDashboard)
async def get_status(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    data = await flora_runtime.snapshot()
    return FloraDashboard(
        status=data["status"],
        deployments=[FloraDeploymentRead.model_validate(x) for x in data["deployments"]],
        agents=[FloraAgentRead.model_validate(x) for x in data["agents"]],
        policies=[FloraPolicyRead.model_validate(x) for x in data["policies"]],
        recent_signals=[FloraSignalRead.model_validate(x) for x in data["recent_signals"]],
        recent_actions=[FloraActionRead.model_validate(x) for x in data["recent_actions"]],
        recent_audits=[FloraAuditRead.model_validate(x) for x in data["recent_audits"]],
        counters=data["counters"],
    )


@router.get("/deployments", response_model=list[FloraDeploymentRead])
async def list_deployments(current_user: User = Depends(require_admin()), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(FloraDeployment).order_by(FloraDeployment.created_at.desc()))
    return [FloraDeploymentRead.model_validate(row) for row in result.scalars().all()]


@router.get("/enrollments", response_model=list[FloraEnrollmentTokenRead])
async def list_enrollments(current_user: User = Depends(require_admin()), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(FloraEnrollmentToken).order_by(FloraEnrollmentToken.created_at.desc()))
    return [FloraEnrollmentTokenRead.model_validate(row) for row in result.scalars().all()]


@router.get("/agents", response_model=list[FloraAgentRead])
async def list_agents(current_user: User = Depends(require_admin()), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(FloraAgent).order_by(FloraAgent.created_at.desc()))
    return [FloraAgentRead.model_validate(row) for row in result.scalars().all()]


@router.get("/policies", response_model=list[FloraPolicyRead])
async def list_policies(current_user: User = Depends(require_admin()), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(FloraPolicy).order_by(FloraPolicy.created_at.desc()))
    return [FloraPolicyRead.model_validate(row) for row in result.scalars().all()]


@router.post("/policies", response_model=FloraPolicyRead, status_code=status.HTTP_201_CREATED)
async def create_policy(
    payload: FloraPolicyCreate,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
):
    policy = FloraPolicy(
        tenant_id=payload.tenant_id,
        name=payload.name,
        description=payload.description,
        scope=payload.scope,
        is_active=True,
    )
    db.add(policy)
    await db.flush()
    version = FloraPolicyVersion(
        policy_id=policy.id,
        version_tag="v1",
        rules=payload.initial_rules,
        thresholds=payload.thresholds,
        notes="Initial Flora policy version",
    )
    db.add(version)
    await db.flush()
    policy.active_version_id = version.id
    await db.commit()
    result = await db.execute(
        select(FloraPolicy).where(FloraPolicy.id == policy.id)
    )
    saved = result.scalar_one()
    return FloraPolicyRead.model_validate(saved)


@router.patch("/policies/{policy_id}", response_model=FloraPolicyRead)
async def update_policy(
    policy_id: str,
    payload: FloraPolicyUpdate,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(FloraPolicy).where(FloraPolicy.id == policy_id))
    policy = result.scalar_one_or_none()
    if not policy:
        raise HTTPException(status_code=404, detail="Flora policy not found")

    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(policy, field, value)

    await db.commit()
    await db.refresh(policy)
    return FloraPolicyRead.model_validate(policy)


@router.post("/policies/{policy_id}/versions", response_model=FloraPolicyVersionRead, status_code=status.HTTP_201_CREATED)
async def add_policy_version(
    policy_id: str,
    payload: FloraPolicyVersionCreate,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(FloraPolicy).where(FloraPolicy.id == policy_id))
    policy = result.scalar_one_or_none()
    if not policy:
        raise HTTPException(status_code=404, detail="Flora policy not found")

    version = FloraPolicyVersion(
        policy_id=policy.id,
        version_tag=payload.version_tag,
        rules=payload.rules,
        thresholds=payload.thresholds,
        notes=payload.notes,
    )
    db.add(version)
    await db.flush()
    policy.active_version_id = version.id
    await db.commit()
    await db.refresh(version)
    return FloraPolicyVersionRead.model_validate(version)


@router.post("/enrollments", response_model=FloraEnrollmentTokenRead, status_code=status.HTTP_201_CREATED)
async def create_enrollment_token(
    payload: FloraEnrollmentTokenCreate,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
):
    token = f"flora_enroll_{secrets.token_urlsafe(24)}"
    enrollment = FloraEnrollmentToken(
        tenant_id=payload.tenant_id,
        deployment_id=payload.deployment_id,
        token=token,
        label=payload.label,
        expires_at=payload.expires_at,
        enrollment_metadata=payload.metadata,
        status=FloraEnrollmentStatus.ACTIVE,
    )
    db.add(enrollment)
    await db.commit()
    await db.refresh(enrollment)
    return FloraEnrollmentTokenRead.model_validate(enrollment)


@router.post("/enrollments/redeem", response_model=FloraAgentRegisterResponse, status_code=status.HTTP_201_CREATED)
async def redeem_enrollment_token(
    payload: FloraEnrollmentTokenRedeem,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(FloraEnrollmentToken).where(FloraEnrollmentToken.token == payload.token))
    enrollment = result.scalar_one_or_none()
    if not enrollment:
        raise HTTPException(status_code=404, detail="Enrollment token not found")
    if enrollment.status != FloraEnrollmentStatus.ACTIVE:
        raise HTTPException(status_code=400, detail="Enrollment token is not active")
    if enrollment.expires_at and enrollment.expires_at < datetime.now(timezone.utc):
        enrollment.status = FloraEnrollmentStatus.EXPIRED
        await db.commit()
        raise HTTPException(status_code=400, detail="Enrollment token expired")

    agent_key = f"flora_{secrets.token_hex(12)}"
    agent = FloraAgent(
        tenant_id=enrollment.tenant_id,
        deployment_id=payload.deployment_id or enrollment.deployment_id,
        enrollment_token_id=enrollment.id,
        agent_key=agent_key,
        name=payload.name,
        agent_type=payload.agent_type,
        version=payload.version,
        capabilities=payload.capabilities,
        config=payload.config,
        status=FloraAgentStatus.OFFLINE,
        health_score=0.0,
        enrolled_at=datetime.now(timezone.utc),
    )
    enrollment.redeemed_at = datetime.now(timezone.utc)
    enrollment.enrollment_metadata = {
        **(enrollment.enrollment_metadata or {}),
        "redeemed_by": getattr(current_user, "email", None),
        "redeemed_agent_name": payload.name,
    }
    db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return FloraAgentRegisterResponse(
        id=agent.id,
        agent_key=agent.agent_key,
        status=agent.status.value,
        message="Flora agent enrolled",
        installer_hint=_installer_hint(enrollment.token),
    )


@router.get("/signals", response_model=list[FloraSignalRead])
async def list_signals(current_user: User = Depends(require_admin()), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(FloraSignal).order_by(FloraSignal.created_at.desc()).limit(100))
    return [FloraSignalRead.model_validate(row) for row in result.scalars().all()]


@router.get("/actions", response_model=list[FloraActionRead])
async def list_actions(current_user: User = Depends(require_admin()), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(FloraAction).order_by(FloraAction.created_at.desc()).limit(100))
    return [FloraActionRead.model_validate(row) for row in result.scalars().all()]


@router.get("/audits", response_model=list[FloraAuditRead])
async def list_audits(current_user: User = Depends(require_admin()), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(FloraActionAudit).order_by(FloraActionAudit.created_at.desc()).limit(100))
    return [FloraAuditRead.model_validate(row) for row in result.scalars().all()]


@router.post("/agents/register", response_model=FloraAgentRegisterResponse, status_code=status.HTTP_201_CREATED)
async def register_agent(
    payload: FloraAgentRegister,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
):
    agent_key = f"flora_{secrets.token_hex(12)}"
    agent = FloraAgent(
        tenant_id=payload.tenant_id,
        deployment_id=payload.deployment_id,
        agent_key=agent_key,
        name=payload.name,
        agent_type=payload.agent_type,
        version=payload.version,
        capabilities=payload.capabilities,
        config=payload.config,
        status=FloraAgentStatus.OFFLINE,
        health_score=0.0,
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return FloraAgentRegisterResponse(
        id=agent.id,
        agent_key=agent.agent_key,
        status=agent.status.value,
        message="Flora agent registered",
        installer_hint="Use the Flora enrollment token or deployment-specific installer to provision this agent.",
    )


@router.post("/agents/{agent_id}/heartbeat", response_model=FloraAgentRead)
async def agent_heartbeat(
    agent_id: str,
    payload: FloraAgentHeartbeatCreate,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(FloraAgent).where(FloraAgent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Flora agent not found")

    agent.status = FloraAgentStatus(payload.status)
    agent.health_score = payload.health_score
    agent.last_heartbeat_at = datetime.now(timezone.utc)
    db.add(FloraAgentHeartbeat(
        agent_id=agent.id,
        status=agent.status,
        health_score=payload.health_score,
        details=payload.details,
    ))
    await db.commit()
    await db.refresh(agent)
    return FloraAgentRead.model_validate(agent)


@router.post("/signals", response_model=FloraSignalRead, status_code=status.HTTP_201_CREATED)
async def ingest_signal(
    payload: FloraSignalCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    signal = FloraSignal(
        tenant_id=payload.tenant_id or getattr(current_user, "tenant_id", None),
        deployment_id=payload.deployment_id,
        agent_id=payload.agent_id,
        source=payload.source,
        event_type=payload.event_type,
        correlation_id=payload.correlation_id,
        payload=payload.payload,
        risk_score=payload.risk_score,
    )
    db.add(signal)
    await db.commit()
    await db.refresh(signal)
    await flora_runtime.publish({
        "tenant_id": signal.tenant_id,
        "deployment_id": signal.deployment_id,
        "agent_id": signal.agent_id,
        "source": signal.source,
        "event_type": signal.event_type,
        "correlation_id": signal.correlation_id,
        "payload": signal.payload,
        "risk_score": signal.risk_score,
    })
    return FloraSignalRead.model_validate(signal)


@router.post("/signals/from-transaction/{transaction_id}")
async def ingest_transaction_signal(
    transaction_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Transaction).where(Transaction.id == transaction_id))
    tx = result.scalar_one_or_none()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    await flora_runtime.publish({
        "tenant_id": tx.tenant_id,
        "source": "transaction",
        "event_type": "transaction_scored",
        "correlation_id": tx.external_id or tx.id,
        "payload": {
            "transaction_id": tx.id,
            "amount": tx.amount,
            "currency": tx.currency,
            "sender_account": tx.sender_account,
            "receiver_account": tx.receiver_account,
            "risk_level": tx.risk_level.value if tx.risk_level else None,
        },
        "risk_score": tx.fraud_score or 0.0,
    })
    return {"status": "queued", "transaction_id": tx.id}
