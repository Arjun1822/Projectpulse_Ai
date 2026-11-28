"""FastAPI authentication, multi-tenant context, and RBAC permission dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_jwt_token
from app.database.session import get_db
from app.models.project import Project
from app.models.rbac import Organization, OrganizationMember, User
from app.services.rbac_service import resolve_user_org_access, user_can_access_project

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class OrgContext:
    """Authenticated user's verified context within a single organization."""

    user: User
    organization: Organization
    membership: OrganizationMember | None
    role_name: str
    permissions: frozenset[str]
    client_ip: str | None = None


def get_client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate Bearer JWT access token and return active User."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_jwt_token(credentials.credentials, expected_type="access")
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Access token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.get(User, str(payload["sub"]))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated.",
        )
    return user


def get_org_context(
    organization_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrgContext:
    """Verify organization existence and user membership (tenant isolation)."""
    org, member, role_name, perms = resolve_user_org_access(db, current_user, organization_id)
    if org is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found.",
        )
    if role_name is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have active membership in this organization.",
        )
    return OrgContext(
        user=current_user,
        organization=org,
        membership=member,
        role_name=role_name,
        permissions=frozenset(perms),
        client_ip=get_client_ip(request),
    )


def require_permission(permission_code: str) -> Callable[..., OrgContext]:
    """Dependency factory enforcing default-deny RBAC permission on an organization route."""

    def _dependency(ctx: OrgContext = Depends(get_org_context)) -> OrgContext:
        if permission_code not in ctx.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission_code}",
            )
        return ctx

    return _dependency


def get_authorized_project(
    db: Session,
    ctx: OrgContext,
    project_id: str,
) -> Project:
    """Load project within ctx.organization and enforce project-level membership."""
    project = db.get(Project, project_id)
    if project is None or project.organization_id != ctx.organization.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    if not user_can_access_project(
        db,
        user=ctx.user,
        role_name=ctx.role_name,
        organization_id=ctx.organization.id,
        project=project,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this project.",
        )
    return project
