"""RBAC seeding, effective permission resolution, project access, and audit logging."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.rbac import (
    ALL_PERMISSIONS,
    ORG_WIDE_PROJECT_ROLES,
    ROLE_DEFINITIONS,
    RoleName,
)
from app.models.project import Project
from app.models.rbac import (
    AuditLog,
    Organization,
    OrganizationMember,
    Permission,
    ProjectMembership,
    Role,
    RolePermission,
    User,
)


def seed_rbac_defaults(db: Session) -> dict[str, Role]:
    """Idempotently ensure all 26 permissions, 6 roles, and role_permissions exist."""
    existing_perms = {p.code: p for p in db.scalars(select(Permission)).all()}
    for code, resource, action, description in ALL_PERMISSIONS:
        if code not in existing_perms:
            perm = Permission(code=code, resource=resource, action=action, description=description)
            db.add(perm)
            db.flush()
            existing_perms[code] = perm

    existing_roles = {r.name: r for r in db.scalars(select(Role)).all()}
    for role_enum, meta in ROLE_DEFINITIONS.items():
        role_name = role_enum.value
        if role_name not in existing_roles:
            role = Role(
                name=role_name,
                scope=str(meta["scope"]),
                description=str(meta["description"]),
                is_system=True,
            )
            db.add(role)
            db.flush()
            existing_roles[role_name] = role

        role = existing_roles[role_name]
        desired_codes = set(meta["permissions"])  # type: ignore[arg-type]
        current_links = db.scalars(
            select(RolePermission).where(RolePermission.role_id == role.id)
        ).all()
        current_perm_ids = {link.permission_id for link in current_links}
        for code in desired_codes:
            perm = existing_perms[code]
            if perm.id not in current_perm_ids:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))

    db.commit()
    return existing_roles


def record_audit_log(
    db: Session,
    *,
    organization_id: str | None,
    actor_user_id: str | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Append an immutable audit log entry."""
    entry = AuditLog(
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details_json=details or {},
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def get_role_permission_codes(db: Session, role_id: str) -> set[str]:
    """Return all permission codes attached to a role."""
    stmt = (
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id == role_id)
    )
    return set(db.scalars(stmt).all())


def resolve_user_org_access(
    db: Session,
    user: User,
    organization_id: str,
) -> tuple[Organization | None, OrganizationMember | None, str | None, set[str]]:
    """Resolve organization, membership, effective role name, and permission codes."""
    org = db.get(Organization, organization_id)
    if org is None or not org.is_active:
        return None, None, None, set()

    member = db.scalar(
        select(OrganizationMember)
        .options(joinedload(OrganizationMember.role))
        .where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == user.id,
        )
    )

    if user.is_platform_admin:
        # Platform admins hold full platform permissions across all active organizations
        platform_role = db.scalar(select(Role).where(Role.name == RoleName.PLATFORM_ADMIN.value))
        perms = (
            get_role_permission_codes(db, platform_role.id)
            if platform_role is not None
            else set(ROLE_DEFINITIONS[RoleName.PLATFORM_ADMIN]["permissions"])  # type: ignore[arg-type]
        )
        return org, member, RoleName.PLATFORM_ADMIN.value, perms

    if member is None or member.status != "active":
        return org, member, None, set()

    role_name = member.role.name
    perms = get_role_permission_codes(db, member.role_id)
    return org, member, role_name, perms


def user_can_access_project(
    db: Session,
    *,
    user: User,
    role_name: str,
    organization_id: str,
    project: Project,
) -> bool:
    """Verify project-level access within an already-verified organization context."""
    if project.organization_id != organization_id:
        return False
    if user.is_platform_admin or role_name in ORG_WIDE_PROJECT_ROLES:
        return True
    if project.owner_user_id == user.id:
        return True
    pm = db.scalar(
        select(ProjectMembership).where(
            ProjectMembership.organization_id == organization_id,
            ProjectMembership.project_id == project.id,
            ProjectMembership.user_id == user.id,
        )
    )
    return pm is not None


def list_visible_projects(
    db: Session,
    *,
    user: User,
    role_name: str,
    organization_id: str,
) -> list[Project]:
    """Return all projects in organization_id that the user is authorized to access."""
    projects = list(
        db.scalars(
            select(Project)
            .where(Project.organization_id == organization_id)
            .order_by(Project.created_at.desc())
        ).all()
    )
    if user.is_platform_admin or role_name in ORG_WIDE_PROJECT_ROLES:
        return projects

    member_project_ids = set(
        db.scalars(
            select(ProjectMembership.project_id).where(
                ProjectMembership.organization_id == organization_id,
                ProjectMembership.user_id == user.id,
            )
        ).all()
    )
    return [
        p for p in projects if p.owner_user_id == user.id or p.id in member_project_ids
    ]
