import secrets
from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, desc, func, and_, or_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user, require_admin
from app.core.security import hash_password, verify_password
from app.database import get_db
from app.models.flora import (
    FloraAction,
    FloraActionAudit,
    FloraActionStatus,
    FloraAgent,
    FloraAgentHeartbeat,
    FloraAgentStatus,
    FloraDeployment,
    FloraEnrollmentAudit,
    FloraEnrollmentAuditAction,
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
    FloraEnrollmentRevokeRequest,
    FloraEnrollmentAuditRead,
    FloraPolicyRead,
    FloraSignalCreate,
    FloraSignalRead,
    FloraActionRead,
    FloraAuditRead,
    FloraAgentRead,
    FloraAgentAuthRequest,
    FloraAgentAuthResponse,
    FloraAgentSecretRotateResponse,
)
from app.flora.runtime import flora_runtime

router = APIRouter(prefix="/flora", tags=["Flora"])


def _is_super_admin_without_tenant(current_user: User) -> bool:
    return current_user.role.value in ("super_admin",) and not getattr(current_user, "tenant_id", None)


def _tenant_id(current_user: User) -> str | None:
    return current_user.tenant_id if not _is_super_admin_without_tenant(current_user) else None


async def _enforce_tenant(result, current_user: User, entity_name: str = "resource"):
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail=f"{entity_name} not found")
    if current_user.role.value not in ("super_admin",) or getattr(current_user, "tenant_id", None):
        if current_user.tenant_id and item.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=404, detail=f"{entity_name} not found")
    return item


async def _log_enrollment_audit(db: AsyncSession, token_id: str, action: FloraEnrollmentAuditAction, actor: str, message: str = None, details: dict = None):
    db.add(FloraEnrollmentAudit(
        enrollment_token_id=token_id,
        action=action,
        actor=actor,
        message=message,
        details=details,
    ))
    await db.flush()


def _apply_tenant_filter(query, model, current_user: User):
    tid = _tenant_id(current_user)
    if tid is not None and hasattr(model, "tenant_id"):
        return query.where(model.tenant_id == tid)
    return query


def _installer_hint(token: str) -> str:
    return (
        "Install Flora agent with this enrollment token, then POST to /api/v1/flora/agents/register "
        f"using enrollment_token={token}."
    )


@router.get("/status", response_model=FloraDashboard)
async def get_status(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    data = await flora_runtime.snapshot(tenant_id=_tenant_id(current_user), db=db)
    return FloraDashboard(
        status=data["status"],
        deployments=[FloraDeploymentRead.model_validate(x) for x in data["deployments"]],
        agents=[FloraAgentRead.from_orm_with_auth(x) for x in data["agents"]],
        policies=[FloraPolicyRead.model_validate(x) for x in data["policies"]],
        recent_signals=[FloraSignalRead.model_validate(x) for x in data["recent_signals"]],
        recent_actions=[FloraActionRead.model_validate(x) for x in data["recent_actions"]],
        recent_audits=[FloraAuditRead.model_validate(x) for x in data["recent_audits"]],
        counters=data["counters"],
    )


@router.get("/deployments", response_model=list[FloraDeploymentRead])
async def list_deployments(current_user: User = Depends(require_admin()), db: AsyncSession = Depends(get_db)):
    query = _apply_tenant_filter(select(FloraDeployment).order_by(FloraDeployment.created_at.desc()), FloraDeployment, current_user)
    result = await db.execute(query)
    return [FloraDeploymentRead.model_validate(row) for row in result.scalars().all()]


@router.get("/enrollments", response_model=list[FloraEnrollmentTokenRead])
async def list_enrollments(current_user: User = Depends(require_admin()), db: AsyncSession = Depends(get_db)):
    query = _apply_tenant_filter(select(FloraEnrollmentToken).order_by(FloraEnrollmentToken.created_at.desc()), FloraEnrollmentToken, current_user)
    result = await db.execute(query)
    return [FloraEnrollmentTokenRead.model_validate(row) for row in result.scalars().all()]


@router.get("/agents", response_model=list[FloraAgentRead])
async def list_agents(current_user: User = Depends(require_admin()), db: AsyncSession = Depends(get_db)):
    query = _apply_tenant_filter(select(FloraAgent).order_by(FloraAgent.created_at.desc()), FloraAgent, current_user)
    result = await db.execute(query)
    return [FloraAgentRead.from_orm_with_auth(row) for row in result.scalars().all()]


@router.get("/policies", response_model=list[FloraPolicyRead])
async def list_policies(current_user: User = Depends(require_admin()), db: AsyncSession = Depends(get_db)):
    query = _apply_tenant_filter(select(FloraPolicy).order_by(FloraPolicy.created_at.desc()), FloraPolicy, current_user)
    result = await db.execute(query)
    return [FloraPolicyRead.model_validate(row) for row in result.scalars().all()]


@router.post("/policies", response_model=FloraPolicyRead, status_code=status.HTTP_201_CREATED)
async def create_policy(
    payload: FloraPolicyCreate,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
):
    policy = FloraPolicy(
        tenant_id=payload.tenant_id or current_user.tenant_id,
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
        select(FloraPolicy).where(FloraPolicy.id == policy.id).options(selectinload(FloraPolicy.versions))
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
    policy = await _enforce_tenant(result, current_user, "Flora policy")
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
    policy = await _enforce_tenant(result, current_user, "Flora policy")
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
    tenant_id = payload.tenant_id or current_user.tenant_id
    token = f"flora_enroll_{secrets.token_urlsafe(24)}"
    enrollment = FloraEnrollmentToken(
        tenant_id=tenant_id,
        deployment_id=payload.deployment_id,
        token=token,
        label=payload.label,
        max_uses=payload.max_uses,
        expires_at=payload.expires_at,
        created_by=current_user.email or current_user.id,
        enrollment_metadata=payload.metadata,
        status=FloraEnrollmentStatus.ACTIVE,
    )
    db.add(enrollment)
    await db.flush()
    await _log_enrollment_audit(
        db, enrollment.id, FloraEnrollmentAuditAction.CREATED,
        actor=current_user.email or current_user.id,
        message=f"Enrollment token '{payload.label}' created",
        details={"max_uses": payload.max_uses, "deployment_id": payload.deployment_id},
    )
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
    if enrollment.status == FloraEnrollmentStatus.REVOKED:
        raise HTTPException(status_code=400, detail="Enrollment token has been revoked")
    if enrollment.status == FloraEnrollmentStatus.EXPIRED:
        raise HTTPException(status_code=400, detail="Enrollment token has expired")
    now = datetime.now(timezone.utc)
    if enrollment.expires_at:
        expires = enrollment.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires < now:
            enrollment.status = FloraEnrollmentStatus.EXPIRED
            await db.flush()
            await _log_enrollment_audit(
                db, enrollment.id, FloraEnrollmentAuditAction.EXPIRED,
                actor="system",
                message="Token expired",
            )
            await db.commit()
            raise HTTPException(status_code=400, detail="Enrollment token expired")
    if enrollment.use_count >= enrollment.max_uses:
        raise HTTPException(status_code=400, detail="Enrollment token has reached its maximum uses")

    agent_secret = secrets.token_hex(24)
    agent_auth_token = f"flora_auth_{secrets.token_urlsafe(24)}"
    agent_key = f"flora_{secrets.token_hex(12)}"
    agent = FloraAgent(
        tenant_id=enrollment.tenant_id,
        deployment_id=payload.deployment_id or enrollment.deployment_id,
        enrollment_token_id=enrollment.id,
        agent_key=agent_key,
        agent_secret_hash=hash_password(agent_secret),
        agent_auth_token=agent_auth_token,
        name=payload.name,
        agent_type=payload.agent_type,
        version=payload.version,
        capabilities=payload.capabilities,
        config=payload.config,
        status=FloraAgentStatus.ONLINE,
        health_score=1.0,
        enrolled_at=datetime.now(timezone.utc),
    )
    enrollment.use_count += 1
    enrollment.redeemed_at = datetime.now(timezone.utc)
    enrollment.enrollment_metadata = {
        **(enrollment.enrollment_metadata or {}),
        "redeemed_by": getattr(current_user, "email", None),
        "redeemed_agent_name": payload.name,
    }
    db.add(agent)
    await db.flush()
    await _log_enrollment_audit(
        db, enrollment.id, FloraEnrollmentAuditAction.REDEEMED,
        actor=current_user.email or current_user.id,
        message=f"Agent '{payload.name}' enrolled",
        details={"agent_id": agent.id, "use_count": enrollment.use_count, "max_uses": enrollment.max_uses},
    )
    await db.commit()
    await db.refresh(agent)
    return FloraAgentRegisterResponse(
        id=agent.id,
        agent_key=agent.agent_key,
        agent_secret=agent_secret,
        agent_auth_token=agent_auth_token,
        status=agent.status.value,
        message="Flora agent enrolled with durable credentials",
        installer_hint=_installer_hint(enrollment.token),
    )


@router.post("/enrollments/{enrollment_id}/revoke", response_model=FloraEnrollmentTokenRead)
async def revoke_enrollment_token(
    enrollment_id: str,
    payload: FloraEnrollmentRevokeRequest = None,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(FloraEnrollmentToken).where(FloraEnrollmentToken.id == enrollment_id))
    enrollment = await _enforce_tenant(result, current_user, "Enrollment token")
    if enrollment.status == FloraEnrollmentStatus.REVOKED:
        raise HTTPException(status_code=400, detail="Enrollment token is already revoked")
    enrollment.status = FloraEnrollmentStatus.REVOKED
    enrollment.revoked_at = datetime.now(timezone.utc)
    enrollment.revoked_reason = payload.reason if payload else None
    await db.flush()
    await _log_enrollment_audit(
        db, enrollment.id, FloraEnrollmentAuditAction.REVOKED,
        actor=current_user.email or current_user.id,
        message=payload.reason if payload else "Revoked by administrator",
        details={"revoked_by": current_user.email},
    )
    await db.commit()
    await db.refresh(enrollment)
    return FloraEnrollmentTokenRead.model_validate(enrollment)


@router.get("/enrollments/{enrollment_id}/audit", response_model=list[FloraEnrollmentAuditRead])
async def get_enrollment_audit_trail(
    enrollment_id: str,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(FloraEnrollmentToken).where(FloraEnrollmentToken.id == enrollment_id))
    await _enforce_tenant(result, current_user, "Enrollment token")
    audit_result = await db.execute(
        select(FloraEnrollmentAudit)
        .where(FloraEnrollmentAudit.enrollment_token_id == enrollment_id)
        .order_by(FloraEnrollmentAudit.created_at.desc())
    )
    return [FloraEnrollmentAuditRead.model_validate(row) for row in audit_result.scalars().all()]


@router.get("/signals", response_model=list[FloraSignalRead])
async def list_signals(current_user: User = Depends(require_admin()), db: AsyncSession = Depends(get_db)):
    query = _apply_tenant_filter(select(FloraSignal).order_by(FloraSignal.created_at.desc()).limit(100), FloraSignal, current_user)
    result = await db.execute(query)
    return [FloraSignalRead.model_validate(row) for row in result.scalars().all()]


@router.get("/actions", response_model=list[FloraActionRead])
async def list_actions(current_user: User = Depends(require_admin()), db: AsyncSession = Depends(get_db)):
    query = _apply_tenant_filter(select(FloraAction).order_by(FloraAction.created_at.desc()).limit(100), FloraAction, current_user)
    result = await db.execute(query)
    return [FloraActionRead.model_validate(row) for row in result.scalars().all()]


@router.get("/audits", response_model=list[FloraAuditRead])
async def list_audits(current_user: User = Depends(require_admin()), db: AsyncSession = Depends(get_db)):
    tid = _tenant_id(current_user)
    action_ids_query = select(FloraAction.id)
    if tid is not None:
        action_ids_query = action_ids_query.where(FloraAction.tenant_id == tid)
    action_ids_result = await db.execute(action_ids_query)
    action_ids = [row[0] for row in action_ids_result.all()]
    if not action_ids:
        return []
    audit_result = await db.execute(
        select(FloraActionAudit)
        .where(FloraActionAudit.action_id.in_(action_ids))
        .order_by(FloraActionAudit.created_at.desc())
        .limit(100)
    )
    return [FloraAuditRead.model_validate(row) for row in audit_result.scalars().all()]


@router.post("/agents/register", response_model=FloraAgentRegisterResponse, status_code=status.HTTP_201_CREATED)
async def register_agent(
    payload: FloraAgentRegister,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
):
    agent_secret = secrets.token_hex(24)
    agent_auth_token = f"flora_auth_{secrets.token_urlsafe(24)}"
    agent_key = f"flora_{secrets.token_hex(12)}"
    agent = FloraAgent(
        tenant_id=payload.tenant_id or current_user.tenant_id,
        deployment_id=payload.deployment_id,
        agent_key=agent_key,
        agent_secret_hash=hash_password(agent_secret),
        agent_auth_token=agent_auth_token,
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
        agent_secret=agent_secret,
        agent_auth_token=agent_auth_token,
        status=agent.status.value,
        message="Flora agent registered with durable credentials",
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
    agent = await _enforce_tenant(result, current_user, "Flora agent")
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
    return FloraAgentRead.from_orm_with_auth(agent)


@router.post("/agents/{agent_id}/disconnect", response_model=FloraAgentRead)
async def disconnect_agent(
    agent_id: str,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(FloraAgent).where(FloraAgent.id == agent_id))
    agent = await _enforce_tenant(result, current_user, "Flora agent")
    agent.status = FloraAgentStatus.OFFLINE
    agent.health_score = 0.0
    agent.disconnected_at = datetime.now(timezone.utc)
    agent.last_heartbeat_at = datetime.now(timezone.utc)
    db.add(FloraAgentHeartbeat(
        agent_id=agent.id,
        status=FloraAgentStatus.OFFLINE,
        health_score=0.0,
        details={"source": "api", "note": "manual disconnect"},
    ))
    await db.commit()
    await db.refresh(agent)
    return FloraAgentRead.from_orm_with_auth(agent)


@router.post("/agents/rotate-secret", response_model=FloraAgentSecretRotateResponse)
async def rotate_agent_secret(
    payload: FloraAgentAuthRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(FloraAgent).where(FloraAgent.agent_key == payload.agent_key))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Flora agent not found")
    if not agent.agent_secret_hash or not verify_password(payload.agent_secret, agent.agent_secret_hash):
        raise HTTPException(status_code=403, detail="Invalid agent credentials")
    new_secret = secrets.token_hex(24)
    new_auth_token = f"flora_auth_{secrets.token_urlsafe(24)}"
    agent.agent_secret_hash = hash_password(new_secret)
    agent.agent_auth_token = new_auth_token
    agent.last_secret_rotated_at = datetime.now(timezone.utc)
    await db.commit()
    return FloraAgentSecretRotateResponse(
        agent_key=agent.agent_key,
        new_agent_secret=new_secret,
        new_agent_auth_token=new_auth_token,
        message="Agent secret rotated",
    )


@router.post("/agents/auth", response_model=FloraAgentAuthResponse)
async def agent_authenticate(
    payload: FloraAgentAuthRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(FloraAgent).where(FloraAgent.agent_key == payload.agent_key))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Flora agent not found")
    if not agent.agent_secret_hash or not verify_password(payload.agent_secret, agent.agent_secret_hash):
        raise HTTPException(status_code=403, detail="Invalid agent credentials")
    if agent.status == FloraAgentStatus.OFFLINE:
        agent.status = FloraAgentStatus.ONLINE
        agent.last_heartbeat_at = datetime.now(timezone.utc)
        await db.commit()
    return FloraAgentAuthResponse(
        agent_key=agent.agent_key,
        agent_auth_token=agent.agent_auth_token or "",
        tenant_id=agent.tenant_id,
        status=agent.status.value,
    )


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


@router.post("/signals/agent/{agent_id}", response_model=FloraSignalRead, status_code=status.HTTP_201_CREATED)
async def ingest_agent_signal(
    agent_id: str,
    payload: FloraSignalCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(FloraAgent).where(FloraAgent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Flora agent not found")
    signal = FloraSignal(
        tenant_id=agent.tenant_id,
        deployment_id=agent.deployment_id or payload.deployment_id,
        agent_id=agent_id,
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
