"""Canonical Role-Based Access Control (RBAC) roles, permissions, and policy rules."""

from __future__ import annotations

from enum import StrEnum


class RoleName(StrEnum):
    PLATFORM_ADMIN = "PLATFORM_ADMIN"
    ORGANIZATION_OWNER = "ORGANIZATION_OWNER"
    ORGANIZATION_ADMIN = "ORGANIZATION_ADMIN"
    PROJECT_MANAGER = "PROJECT_MANAGER"
    TEAM_MEMBER = "TEAM_MEMBER"
    VIEWER = "VIEWER"


ALL_PERMISSIONS: tuple[tuple[str, str, str, str], ...] = (
    ("organization:read", "organization", "read", "View organization details and settings"),
    ("organization:update", "organization", "update", "Modify organization details and settings"),
    ("users:read", "users", "read", "View organization users and memberships"),
    ("users:create", "users", "create", "Invite or add members to an organization"),
    ("users:update", "users", "update", "Update member details and profile metadata"),
    ("users:deactivate", "users", "deactivate", "Deactivate or remove organization members"),
    ("roles:read", "roles", "read", "View roles and permission matrices"),
    ("roles:assign", "roles", "assign", "Assign or modify member roles"),
    ("projects:read", "projects", "read", "View projects and milestones"),
    ("projects:create", "projects", "create", "Create new software projects"),
    ("projects:update", "projects", "update", "Edit project details, progress, and deadlines"),
    ("projects:delete", "projects", "delete", "Delete projects within organization"),
    ("tasks:read", "tasks", "read", "View tasks, sprints, and dependencies"),
    ("tasks:create", "tasks", "create", "Create tasks and sprints"),
    ("tasks:update", "tasks", "update", "Update task status, priority, and progress"),
    ("tasks:assign", "tasks", "assign", "Assign tasks to team members"),
    ("tasks:delete", "tasks", "delete", "Delete tasks"),
    ("risks:read", "risks", "read", "View risk scores, predictions, and explanations"),
    ("risks:predict", "risks", "predict", "Run risk predictions and what-if simulations"),
    ("alerts:read", "alerts", "read", "View early warning alerts"),
    ("alerts:manage", "alerts", "manage", "Acknowledge, assign, and resolve alerts"),
    ("reports:read", "reports", "read", "View project risk reports"),
    ("reports:export", "reports", "export", "Download CSV/JSON/PDF risk reports"),
    ("integrations:read", "integrations", "read", "View Jira and external integration status"),
    ("integrations:manage", "integrations", "manage", "Configure and sync Jira integrations"),
    ("audit_logs:read", "audit_logs", "read", "Inspect organization security and admin audit logs"),
)

ALL_PERMISSION_CODES: frozenset[str] = frozenset(code for code, _, _, _ in ALL_PERMISSIONS)

ROLE_DEFINITIONS: dict[RoleName, dict[str, object]] = {
    RoleName.PLATFORM_ADMIN: {
        "scope": "platform",
        "description": "Platform-wide administrator across all organizations.",
        "permissions": set(ALL_PERMISSION_CODES),
    },
    RoleName.ORGANIZATION_OWNER: {
        "scope": "organization",
        "description": "Full owner and administrator within an organization.",
        "permissions": set(ALL_PERMISSION_CODES),
    },
    RoleName.ORGANIZATION_ADMIN: {
        "scope": "organization",
        "description": "Organization administrator restricted from modifying or granting owner/platform roles.",
        "permissions": set(ALL_PERMISSION_CODES),
    },
    RoleName.PROJECT_MANAGER: {
        "scope": "project",
        "description": "Manages assigned projects, tasks, sprints, resources, and project risk workflows.",
        "permissions": {
            "organization:read",
            "users:read",
            "roles:read",
            "projects:read",
            "projects:create",
            "projects:update",
            "tasks:read",
            "tasks:create",
            "tasks:update",
            "tasks:assign",
            "tasks:delete",
            "risks:read",
            "risks:predict",
            "alerts:read",
            "alerts:manage",
            "reports:read",
            "reports:export",
            "integrations:read",
        },
    },
    RoleName.TEAM_MEMBER: {
        "scope": "project",
        "description": "Contributes to assigned projects and updates permitted tasks.",
        "permissions": {
            "organization:read",
            "users:read",
            "projects:read",
            "tasks:read",
            "tasks:create",
            "tasks:update",
            "risks:read",
            "alerts:read",
            "reports:read",
        },
    },
    RoleName.VIEWER: {
        "scope": "project",
        "description": "Read-only access to explicitly permitted projects and reports.",
        "permissions": {
            "organization:read",
            "projects:read",
            "tasks:read",
            "risks:read",
            "alerts:read",
            "reports:read",
        },
    },
}

ORG_WIDE_PROJECT_ROLES: frozenset[str] = frozenset(
    {
        RoleName.PLATFORM_ADMIN.value,
        RoleName.ORGANIZATION_OWNER.value,
        RoleName.ORGANIZATION_ADMIN.value,
    }
)

PROJECT_SCOPED_ROLES: frozenset[str] = frozenset(
    {
        RoleName.PROJECT_MANAGER.value,
        RoleName.TEAM_MEMBER.value,
        RoleName.VIEWER.value,
    }
)

PROTECTED_HIGH_ROLES: frozenset[str] = frozenset(
    {
        RoleName.PLATFORM_ADMIN.value,
        RoleName.ORGANIZATION_OWNER.value,
    }
)


def can_actor_manage_target_role(
    actor_role: str,
    target_current_role: str | None,
    target_new_role: str | None,
    *,
    is_platform_admin: bool = False,
) -> tuple[bool, str | None]:
    """Enforce privilege-escalation boundaries for member role changes and deactivation."""
    if is_platform_admin or actor_role == RoleName.PLATFORM_ADMIN.value:
        return True, None

    if target_new_role == RoleName.PLATFORM_ADMIN.value:
        return False, "Only a PLATFORM_ADMIN can assign the PLATFORM_ADMIN role."

    if actor_role == RoleName.ORGANIZATION_OWNER.value:
        if target_current_role == RoleName.PLATFORM_ADMIN.value:
            return False, "Organization owners cannot modify a PLATFORM_ADMIN membership."
        return True, None

    if actor_role == RoleName.ORGANIZATION_ADMIN.value:
        if target_current_role in PROTECTED_HIGH_ROLES:
            return False, "Organization admins cannot modify or remove an organization owner or platform admin."
        if target_new_role in PROTECTED_HIGH_ROLES:
            return False, "Organization admins cannot promote users to owner or platform administrator."
        return True, None

    return False, "Insufficient role privileges to manage organization memberships."
