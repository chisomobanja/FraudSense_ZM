from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.sql import Select
from app.database import get_db
from app.models.user import User, UserRole
from app.core.security import decode_access_token

bearer_scheme = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_access_token(credentials.credentials)
    if not payload:
        raise credentials_exception

    user_id: str = payload.get("sub")
    if not user_id:
        raise credentials_exception

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise credentials_exception
    return user


def require_roles(*roles: UserRole):
    async def _check(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required: {[r.value for r in roles]}",
            )
        return current_user
    return _check


def require_admin():
    return require_roles(UserRole.SUPER_ADMIN, UserRole.ADMIN)


def require_analyst():
    return require_roles(UserRole.SUPER_ADMIN, UserRole.ADMIN, UserRole.ANALYST)


def is_global_super_admin(user: User) -> bool:
    return user.role == UserRole.SUPER_ADMIN and not user.tenant_id


def get_actor_tenant_id(user: User) -> str | None:
    return None if is_global_super_admin(user) else user.tenant_id


def resolve_tenant_id_for_write(current_user: User, requested_tenant_id: str | None = None) -> str | None:
    if is_global_super_admin(current_user):
        return requested_tenant_id

    if current_user.tenant_id and requested_tenant_id and requested_tenant_id != current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant writes are not allowed.",
        )
    return current_user.tenant_id or requested_tenant_id


def scope_query_to_tenant(query: Select, model, current_user: User) -> Select:
    if is_global_super_admin(current_user) or not hasattr(model, "tenant_id"):
        return query
    # Tenant users see their tenant; users with no tenant only see unassigned (NULL)
    # records instead of every tenant's data.
    if current_user.tenant_id is None:
        return query.where(model.tenant_id.is_(None))
    return query.where(model.tenant_id == current_user.tenant_id)


def ensure_record_tenant_access(current_user: User, record) -> None:
    if is_global_super_admin(current_user):
        return
    record_tenant_id = getattr(record, "tenant_id", None)
    if record_tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found")
