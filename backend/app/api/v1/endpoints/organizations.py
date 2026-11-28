"""Organization management, member RBAC administration, roles, permissions, and audit logs."""

from __future__ import annotations

import re
import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import OrgContext, get_client_ip, get_current_user, require_permission
from app.core.config import settings
from app.core.rbac import RoleName, can_actor_manage_target_role
from app.core.security import hash_password
from app.database.session import get_db
from app.models.rbac import (
    AuditLog,
    Organization,
    OrganizationMember,
    Permission,
    ProjectMembership,
    Role,
    User,
)
from app.models.risk import NotificationPreference
from app.schemas.rbac import (
    AuditLogResponse,
    MemberInviteRequest,
    MemberUpdateRequest,
    OrganizationCreate,
    OrganizationMemberResponse,
    OrganizationResponse,
    OrganizationUpdate,
    PaginatedAuditLogsResponse,
    PermissionResponse,
    RoleResponse,
)
from app.services.rbac_service import (
    get_role_permission_codes,
    record_audit_log,
    resolve_user_org_access,
    seed_rbac_defaults,
)

router = APIRouter(tags=["organizations_and_rbac"])


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:80] or "organization"


@router.get("/roles", response_model=list[RoleResponse])
def list_roles(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RoleResponse]:
    """List canonical RBAC roles and their effective permissions."""
    _ = current_user
    seed_rbac_defaults(db)
    roles = db.scalars(select(Role).order_by(Role.name)).all()
    return [
        RoleResponse(
            id=r.id,
            name=r.name,
            scope=r.scope,
            description=r.description,
            is_system=r.is_system,
            permissions=sorted(get_role_permission_codes(db, r.id)),
        )
        for r in roles
    ]


@router.get("/permissions", response_model=list[PermissionResponse])
def list_permissions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PermissionResponse]:
    """List all granular system permissions."""
    _ = current_user
    seed_rbac_defaults(db)
    perms = db.scalars(select(Permission).order_by(Permission.code)).all()
    return [
        PermissionResponse(
            id=p.id,
            code=p.code,
            resource=p.resource,
            action=p.action,
            description=p.description,
        )
        for p in perms
    ]


@router.get("/organizations", response_model=list[OrganizationResponse])
def list_my_organizations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrganizationResponse]:
    """List active organizations accessible to the current user."""
    seed_rbac_defaults(db)
    if current_user.is_platform_admin:
        orgs = db.scalars(
            select(Organization).where(Organization.is_active.is_(True)).order_by(Organization.created_at)
        ).all()
        results: list[OrganizationResponse] = []
        for org in orgs:
            _, _, role_name, perms = resolve_user_org_access(db, current_user, org.id)
            results.append(
                OrganizationResponse(
                    id=org.id,
                    name=org.name,
                    slug=org.slug,
                    industry=org.industry,
                    settings_json=org.settings_json,
                    is_active=org.is_active,
                    role_name=role_name,
                    permissions=sorted(perms),
                    created_at=org.created_at,
                )
            )
        return results

    memberships = db.scalars(
        select(OrganizationMember)
        .options(joinedload(OrganizationMember.organization), joinedload(OrganizationMember.role))
        .where(
            OrganizationMember.user_id == current_user.id,
            OrganizationMember.status == "active",
        )
    ).all()
    return [
        OrganizationResponse(
            id=m.organization.id,
            name=m.organization.name,
            slug=m.organization.slug,
            industry=m.organization.industry,
            settings_json=m.organization.settings_json,
            is_active=m.organization.is_active,
            role_name=m.role.name,
            permissions=sorted(get_role_permission_codes(db, m.role_id)),
            created_at=m.organization.created_at,
        )
        for m in memberships
        if m.organization.is_active
    ]


@router.post("/organizations", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrganizationCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    """Create a new organization and assign the creator as ORGANIZATION_OWNER."""
    roles = seed_rbac_defaults(db)
    base_slug = _slugify(payload.name)
    slug = base_slug
    if db.scalar(select(Organization).where(Organization.slug == slug)) is not None:
        slug = f"{base_slug[:70]}-{uuid.uuid4().hex[:6]}"

    org = Organization(
        name=payload.name.strip(),
        slug=slug,
        industry=payload.industry.strip(),
        settings_json={"delay_tolerance_days": settings.DEFAULT_DELAY_TOLERANCE_DAYS},
    )
    db.add(org)
    db.flush()

    owner_role = roles[RoleName.ORGANIZATION_OWNER.value]
    db.add(
        OrganizationMember(
            organization_id=org.id,
            user_id=current_user.id,
            role_id=owner_role.id,
            status="active",
            invited_by_user_id=current_user.id,
        )
    )
    db.add(
        NotificationPreference(
            organization_id=org.id,
            user_id=current_user.id,
        )
    )
    record_audit_log(
        db,
        organization_id=org.id,
        actor_user_id=current_user.id,
        action="organization.created",
        resource_type="organization",
        resource_id=org.id,
        details={"name": org.name, "slug": org.slug},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(org)

    eff_role = RoleName.PLATFORM_ADMIN.value if current_user.is_platform_admin else RoleName.ORGANIZATION_OWNER.value
    perms = sorted(get_role_permission_codes(db, roles[eff_role].id))
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        industry=org.industry,
        settings_json=org.settings_json,
        is_active=org.is_active,
        role_name=eff_role,
        permissions=perms,
        created_at=org.created_at,
    )


@router.get("/organizations/{organization_id}", response_model=OrganizationResponse)
def get_organization(
    ctx: OrgContext = Depends(require_permission("organization:read")),
) -> OrganizationResponse:
    """Return details of an organization the authenticated user belongs to."""
    org = ctx.organization
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        industry=org.industry,
        settings_json=org.settings_json,
        is_active=org.is_active,
        role_name=ctx.role_name,
        permissions=sorted(ctx.permissions),
        created_at=org.created_at,
    )


@router.patch("/organizations/{organization_id}", response_model=OrganizationResponse)
def update_organization(
    payload: OrganizationUpdate,
    ctx: OrgContext = Depends(require_permission("organization:update")),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    """Update organization settings and metadata."""
    org = db.get(Organization, ctx.organization.id)
    assert org is not None
    if payload.name is not None:
        org.name = payload.name.strip()
    if payload.industry is not None:
        org.industry = payload.industry.strip()
    if payload.settings_json is not None:
        org.settings_json = {**org.settings_json, **payload.settings_json}

    record_audit_log(
        db,
        organization_id=org.id,
        actor_user_id=ctx.user.id,
        action="organization.updated",
        resource_type="organization",
        resource_id=org.id,
        details={"updated_fields": payload.model_dump(exclude_none=True)},
        ip_address=ctx.client_ip,
    )
    db.commit()
    db.refresh(org)

    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        industry=org.industry,
        settings_json=org.settings_json,
        is_active=org.is_active,
        role_name=ctx.role_name,
        permissions=sorted(ctx.permissions),
        created_at=org.created_at,
    )


@router.get("/organizations/{organization_id}/members", response_model=list[OrganizationMemberResponse])
def list_organization_members(
    ctx: OrgContext = Depends(require_permission("users:read")),
    db: Session = Depends(get_db),
) -> list[OrganizationMemberResponse]:
    """List all members of the verified organization."""
    rows = db.scalars(
        select(OrganizationMember)
        .options(joinedload(OrganizationMember.user), joinedload(OrganizationMember.role))
        .where(OrganizationMember.organization_id == ctx.organization.id)
        .order_by(OrganizationMember.joined_at)
    ).all()
    return [
        OrganizationMemberResponse(
            id=m.id,
            organization_id=m.organization_id,
            user_id=m.user_id,
            email=m.user.email,
            full_name=m.user.full_name,
            job_title=m.user.job_title,
            role_name=m.role.name,
            status=m.status,
            user_is_active=m.user.is_active,
            joined_at=m.joined_at,
        )
        for m in rows
    ]


@router.post(
    "/organizations/{organization_id}/members",
    response_model=OrganizationMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_organization_member(
    payload: MemberInviteRequest,
    ctx: OrgContext = Depends(require_permission("users:create")),
    db: Session = Depends(get_db),
) -> OrganizationMemberResponse:
    """Add or invite a user to the organization with role-assignment enforcement."""
    if "roles:assign" not in ctx.permissions:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Missing required permission: roles:assign")

    roles = seed_rbac_defaults(db)
    if payload.role_name not in roles:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown role: {payload.role_name}")

    allowed, reason = can_actor_manage_target_role(
        ctx.role_name,
        None,
        payload.role_name,
        is_platform_admin=ctx.user.is_platform_admin,
    )
    if not allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=reason)

    email_norm = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email_norm))
    created_new_user = False
    if user is None:
        raw_pwd = payload.initial_password or secrets.token_urlsafe(16)
        user = User(
            email=email_norm,
            full_name=payload.full_name.strip(),
            job_title=payload.job_title.strip(),
            password_hash=hash_password(raw_pwd),
            is_active=True,
            is_platform_admin=False,
        )
        db.add(user)
        db.flush()
        created_new_user = True

    existing_member = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == ctx.organization.id,
            OrganizationMember.user_id == user.id,
        )
    )
    if existing_member is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User is already a member of this organization.")

    target_role = roles[payload.role_name]
    member = OrganizationMember(
        organization_id=ctx.organization.id,
        user_id=user.id,
        role_id=target_role.id,
        status="active",
        invited_by_user_id=ctx.user.id,
    )
    db.add(member)
    if (
        db.scalar(
            select(NotificationPreference).where(
                NotificationPreference.organization_id == ctx.organization.id,
                NotificationPreference.user_id == user.id,
            )
        )
        is None
    ):
        db.add(NotificationPreference(organization_id=ctx.organization.id, user_id=user.id))

    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="member.added",
        resource_type="organization_member",
        resource_id=user.id,
        details={
            "target_email": user.email,
            "role_name": target_role.name,
            "created_new_user": created_new_user,
        },
        ip_address=ctx.client_ip,
    )
    db.commit()
    db.refresh(member)

    return OrganizationMemberResponse(
        id=member.id,
        organization_id=member.organization_id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        job_title=user.job_title,
        role_name=target_role.name,
        status=member.status,
        user_is_active=user.is_active,
        joined_at=member.joined_at,
    )


@router.patch(
    "/organizations/{organization_id}/members/{user_id}",
    response_model=OrganizationMemberResponse,
)
def update_organization_member(
    user_id: str,
    payload: MemberUpdateRequest,
    ctx: OrgContext = Depends(require_permission("users:update")),
    db: Session = Depends(get_db),
) -> OrganizationMemberResponse:
    """Update member role, status, profile, or active state with privilege-escalation guards."""
    roles = seed_rbac_defaults(db)
    member = db.scalar(
        select(OrganizationMember)
        .options(joinedload(OrganizationMember.user), joinedload(OrganizationMember.role))
        .where(
            OrganizationMember.organization_id == ctx.organization.id,
            OrganizationMember.user_id == user_id,
        )
    )
    if member is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization member not found.")

    current_role_name = member.role.name
    requested_role_name = payload.role_name

    if requested_role_name is not None:
        if "roles:assign" not in ctx.permissions:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Missing required permission: roles:assign")
        if requested_role_name not in roles:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown role: {requested_role_name}")

    if payload.is_active is False or payload.status == "suspended":
        if "users:deactivate" not in ctx.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Missing required permission: users:deactivate",
            )

    allowed, reason = can_actor_manage_target_role(
        ctx.role_name,
        current_role_name,
        requested_role_name,
        is_platform_admin=ctx.user.is_platform_admin,
    )
    if not allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=reason)

    # Guard against removing/demoting the last active ORGANIZATION_OWNER
    if current_role_name == RoleName.ORGANIZATION_OWNER.value and (
        (requested_role_name is not None and requested_role_name != RoleName.ORGANIZATION_OWNER.value)
        or payload.status == "suspended"
        or payload.is_active is False
    ):
        owner_role = roles[RoleName.ORGANIZATION_OWNER.value]
        other_owners = db.scalar(
            select(func.count(OrganizationMember.id)).where(
                OrganizationMember.organization_id == ctx.organization.id,
                OrganizationMember.role_id == owner_role.id,
                OrganizationMember.status == "active",
                OrganizationMember.user_id != member.user_id,
            )
        )
        if not other_owners:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Organization must retain at least one active ORGANIZATION_OWNER.",
            )

    if requested_role_name is not None:
        member.role_id = roles[requested_role_name].id
    if payload.status is not None:
        member.status = payload.status
    if payload.is_active is not None:
        member.user.is_active = payload.is_active
    if payload.full_name is not None:
        member.user.full_name = payload.full_name.strip()
    if payload.job_title is not None:
        member.user.job_title = payload.job_title.strip()

    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="member.updated",
        resource_type="organization_member",
        resource_id=member.user_id,
        details={
            "previous_role": current_role_name,
            "changes": payload.model_dump(exclude_none=True),
        },
        ip_address=ctx.client_ip,
    )
    db.commit()
    db.refresh(member)

    updated_role = db.get(Role, member.role_id)
    assert updated_role is not None
    return OrganizationMemberResponse(
        id=member.id,
        organization_id=member.organization_id,
        user_id=member.user_id,
        email=member.user.email,
        full_name=member.user.full_name,
        job_title=member.user.job_title,
        role_name=updated_role.name,
        status=member.status,
        user_is_active=member.user.is_active,
        joined_at=member.joined_at,
    )


@router.delete(
    "/organizations/{organization_id}/members/{user_id}",
    status_code=status.HTTP_200_OK,
)
def remove_organization_member(
    user_id: str,
    ctx: OrgContext = Depends(require_permission("users:deactivate")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Remove a user's membership from the organization and clean up project memberships."""
    roles = seed_rbac_defaults(db)
    member = db.scalar(
        select(OrganizationMember)
        .options(joinedload(OrganizationMember.role), joinedload(OrganizationMember.user))
        .where(
            OrganizationMember.organization_id == ctx.organization.id,
            OrganizationMember.user_id == user_id,
        )
    )
    if member is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization member not found.")

    allowed, reason = can_actor_manage_target_role(
        ctx.role_name,
        member.role.name,
        None,
        is_platform_admin=ctx.user.is_platform_admin,
    )
    if not allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=reason)

    if member.role.name == RoleName.ORGANIZATION_OWNER.value:
        owner_role = roles[RoleName.ORGANIZATION_OWNER.value]
        other_owners = db.scalar(
            select(func.count(OrganizationMember.id)).where(
                OrganizationMember.organization_id == ctx.organization.id,
                OrganizationMember.role_id == owner_role.id,
                OrganizationMember.status == "active",
                OrganizationMember.user_id != user_id,
            )
        )
        if not other_owners:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot remove the last active ORGANIZATION_OWNER.",
            )

    for pm in db.scalars(
        select(ProjectMembership).where(
            ProjectMembership.organization_id == ctx.organization.id,
            ProjectMembership.user_id == user_id,
        )
    ).all():
        db.delete(pm)

    target_email = member.user.email
    target_role = member.role.name
    db.delete(member)
    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="member.removed",
        resource_type="organization_member",
        resource_id=user_id,
        details={"target_email": target_email, "previous_role": target_role},
        ip_address=ctx.client_ip,
    )
    db.commit()
    return {"message": "Member removed from organization."}


@router.get("/organizations/{organization_id}/audit-logs", response_model=PaginatedAuditLogsResponse)
def list_audit_logs(
    action: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    ctx: OrgContext = Depends(require_permission("audit_logs:read")),
    db: Session = Depends(get_db),
) -> PaginatedAuditLogsResponse:
    """List immutable security and administrative audit logs for the organization."""
    stmt = select(AuditLog).where(AuditLog.organization_id == ctx.organization.id)
    count_stmt = select(func.count(AuditLog.id)).where(AuditLog.organization_id == ctx.organization.id)
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action.strip()}%"))
        count_stmt = count_stmt.where(AuditLog.action.ilike(f"%{action.strip()}%"))

    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(
        stmt.order_by(AuditLog.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    actor_ids = {r.actor_user_id for r in rows if r.actor_user_id}
    actor_emails: dict[str, str] = {}
    if actor_ids:
        for u in db.scalars(select(User).where(User.id.in_(actor_ids))).all():
            actor_emails[u.id] = u.email

    return PaginatedAuditLogsResponse(
        items=[
            AuditLogResponse(
                id=r.id,
                organization_id=r.organization_id,
                actor_user_id=r.actor_user_id,
                actor_email=actor_emails.get(r.actor_user_id) if r.actor_user_id else None,
                action=r.action,
                resource_type=r.resource_type,
                resource_id=r.resource_id,
                details_json=r.details_json,
                ip_address=r.ip_address,
                created_at=r.created_at,
            )
            for r in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )
