# ProjectPulse AI — RBAC Permission Matrix

**Authoritative Source:** [backend/app/core/rbac.py](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/backend/app/core/rbac.py) and [backend/app/api/deps.py](file:///C:/Users/aduva/OneDrive/Desktop/projectTracker/backend/app/api/deps.py)

Every protected backend API route verifies an authenticated user's active membership within `{organization_id}` (`get_org_context`) and enforces one of the 26 granular permission codes via `require_permission(...)` (default-deny). Project routes additionally enforce `get_authorized_project(...)` so project-scoped roles can access only projects they own or are assigned to in `project_memberships`.

---

## 1. Canonical Roles (6)

| Role | Scope | Access Summary |
| :--- | :--- | :--- |
| `PLATFORM_ADMIN` | Platform (`is_platform_admin=True`) | Full access across all active organizations and platform admin role assignment. |
| `ORGANIZATION_OWNER` | Organization | Full control of their organization, all projects, settings, billing/owner delegation, and audit logs. |
| `ORGANIZATION_ADMIN` | Organization | Organization-wide administration; blocked by `can_actor_manage_target_role()` from altering or promoting `ORGANIZATION_OWNER` or `PLATFORM_ADMIN`. |
| `PROJECT_MANAGER` | Project | Org-level read + project creation; full operational control over owned/assigned projects, tasks, sprints, resources, risk predictions, and alert triage. |
| `TEAM_MEMBER` | Project | View assigned projects, create tasks without reassigning others (`tasks:assign` excluded), update tasks, view risks/alerts/reports. |
| `VIEWER` | Project | Strictly read-only access to assigned projects, tasks, risk metrics, alerts, and JSON reports (`reports:export` excluded). |

---

## 2. Permission Matrix (26 Permissions × 6 Roles)

| Permission Code | PLATFORM_ADMIN | ORGANIZATION_OWNER | ORGANIZATION_ADMIN | PROJECT_MANAGER | TEAM_MEMBER | VIEWER |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `organization:read` | Allow | Allow | Allow | Allow | Allow | Allow |
| `organization:update` | Allow | Allow | Allow | Deny | Deny | Deny |
| `users:read` | Allow | Allow | Allow | Allow | Allow | Deny |
| `users:create` | Allow | Allow | Allow | Deny | Deny | Deny |
| `users:update` | Allow | Allow | Allow | Deny | Deny | Deny |
| `users:deactivate` | Allow | Allow | Allow | Deny | Deny | Deny |
| `roles:read` | Allow | Allow | Allow | Allow | Deny | Deny |
| `roles:assign` | Allow | Allow | Allow (bounded) | Deny | Deny | Deny |
| `projects:read` | Allow | Allow | Allow | Allow (scoped) | Allow (scoped) | Allow (scoped) |
| `projects:create` | Allow | Allow | Allow | Allow | Deny | Deny |
| `projects:update` | Allow | Allow | Allow | Allow (scoped) | Deny | Deny |
| `projects:delete` | Allow | Allow | Allow | Deny | Deny | Deny |
| `tasks:read` | Allow | Allow | Allow | Allow (scoped) | Allow (scoped) | Allow (scoped) |
| `tasks:create` | Allow | Allow | Allow | Allow (scoped) | Allow (scoped) | Deny |
| `tasks:update` | Allow | Allow | Allow | Allow (scoped) | Allow (scoped) | Deny |
| `tasks:assign` | Allow | Allow | Allow | Allow (scoped) | Deny | Deny |
| `tasks:delete` | Allow | Allow | Allow | Allow (scoped) | Deny | Deny |
| `risks:read` | Allow | Allow | Allow | Allow (scoped) | Allow (scoped) | Allow (scoped) |
| `risks:predict` | Allow | Allow | Allow | Allow (scoped) | Deny | Deny |
| `alerts:read` | Allow | Allow | Allow | Allow (scoped) | Allow (scoped) | Allow (scoped) |
| `alerts:manage` | Allow | Allow | Allow | Allow (scoped) | Deny | Deny |
| `reports:read` | Allow | Allow | Allow | Allow (scoped) | Allow (scoped) | Allow (scoped) |
| `reports:export` | Allow | Allow | Allow | Allow (scoped) | Deny | Deny |
| `integrations:read` | Allow | Allow | Allow | Allow | Deny | Deny |
| `integrations:manage` | Allow | Allow | Allow | Deny | Deny | Deny |
| `audit_logs:read` | Allow | Allow | Allow | Deny | Deny | Deny |

---

## 3. Privilege-Escalation & Isolation Rules

1. **Tenant Isolation (`get_org_context`):** Requests under `/api/v1/organizations/{organization_id}/...` reject non-members with `HTTP 403` and cross-tenant project lookups with `HTTP 404` (or `HTTP 403`).
2. **Project Scoping (`user_can_access_project`):** `PROJECT_MANAGER`, `TEAM_MEMBER`, and `VIEWER` only access projects where `owner_user_id == user.id` or an active row exists in `project_memberships`.
3. **Protected High Roles (`can_actor_manage_target_role`):**
   - Only `PLATFORM_ADMIN` can assign `PLATFORM_ADMIN`.
   - `ORGANIZATION_ADMIN` cannot promote users to `ORGANIZATION_OWNER` or `PLATFORM_ADMIN`, and cannot modify, deactivate, or delete an `ORGANIZATION_OWNER`.
   - Removing or deactivating the last active `ORGANIZATION_OWNER` in a tenant is rejected with `HTTP 400`.
4. **Verified by Tests:** Covered by `tests/unit/test_rbac_unit.py` and `tests/integration/test_rbac_and_auth.py`.
