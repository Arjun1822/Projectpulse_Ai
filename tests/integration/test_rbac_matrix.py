# tests/integration/test_rbac_matrix.py
"""RBAC permission matrix integration tests.

Covers the six defined roles, their allowed/denied operations, organization
and project scoping, and cross-organization isolation.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

# Re-use the existing fixture from the existing test module.
# Importing the fixture makes it available for pytest without redefining it.
from tests.integration.test_rbac_and_auth import rbac_env  # noqa: F401


def _lookup_user_id(db: Session, email: str) -> str:
    from app.models.rbac import User

    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        raise ValueError(f"User {email} not found in DB")
    return str(user.id)


def _register_user(client: TestClient, email: str, org_name: str) -> tuple[str, str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass!123",
            "full_name": "Test User",
            "job_title": "Engineer",
            "organization_name": org_name,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return data["access_token"], data["memberships"][0]["organization_id"], data["memberships"][0]["role_name"]


def _set_role(db: Session, user_id: str, org_id: str, role_name: str) -> None:
    from app.models.rbac import OrganizationMember, Role
    from app.services.rbac_service import seed_rbac_defaults

    seed_rbac_defaults(db)
    role = db.scalar(select(Role).where(Role.name == role_name))
    if role is None:
        raise ValueError(f"Role {role_name} not found")

    db.execute(
        update(OrganizationMember)
        .where(
            OrganizationMember.user_id == user_id,
            OrganizationMember.organization_id == org_id,
        )
        .values(role_id=role.id)
    )
    db.commit()


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# Representative permissions mapped to the real API endpoints enforcing them.
PERMISSION_ENDPOINTS = {
    "organization:read": ("GET", "/api/v1/organizations/{org_id}"),
    "organization:update": ("PATCH", "/api/v1/organizations/{org_id}"),
    "projects:read": ("GET", "/api/v1/organizations/{org_id}/projects"),
    "projects:create": ("POST", "/api/v1/organizations/{org_id}/projects"),
    "projects:update": ("PATCH", "/api/v1/organizations/{org_id}/projects/{project_id}"),
    "tasks:create": ("POST", "/api/v1/organizations/{org_id}/projects/{project_id}/tasks"),
    "tasks:update": ("PATCH", "/api/v1/organizations/{org_id}/projects/{project_id}/tasks/{task_id}"),
    "alerts:manage": ("PATCH", "/api/v1/organizations/{org_id}/alerts/{alert_id}"),
    "reports:export": ("GET", "/api/v1/organizations/{org_id}/reports/projects/{project_id}?format=csv"),
}


def _load_expected_permissions() -> dict[str, set[str]]:
    from app.core.rbac import ALL_PERMISSION_CODES, ROLE_DEFINITIONS

    expected: dict[str, set[str]] = {}
    for role_enum, meta in ROLE_DEFINITIONS.items():
        expected[role_enum.value] = set(meta["permissions"])  # type: ignore[arg-type]
    all_codes = set(ALL_PERMISSION_CODES)
    for role in ("PLATFORM_ADMIN", "ORGANIZATION_OWNER", "ORGANIZATION_ADMIN"):
        expected[role] = all_codes
    return expected


EXPECTED_PERMISSIONS = _load_expected_permissions()


@pytest.mark.parametrize(
    "role_name",
    [
        "PLATFORM_ADMIN",
        "ORGANIZATION_OWNER",
        "ORGANIZATION_ADMIN",
        "PROJECT_MANAGER",
        "TEAM_MEMBER",
        "VIEWER",
    ],
)
def test_role_permissions(rbac_env, role_name: str) -> None:
    client, SessionLocal = rbac_env
    token, org_id, _ = _register_user(
        client,
        f"{role_name.lower()}@example.com",
        f"{role_name} Org",
    )

    # Create a setup project with schedule lag (>15 pts) so baseline scoring seeds an OPEN alert.
    proj_resp = client.post(
        f"/api/v1/organizations/{org_id}/projects",
        headers=_auth_header(token),
        json={
            "name": "Setup Project",
            "code": "SP",
            "planned_start_date": "2023-01-01",
            "planned_end_date": "2023-12-31",
            "planned_progress": 75.0,
            "actual_progress": 40.0,
        },
    )
    assert proj_resp.status_code == 201, proj_resp.text
    setup_project_id = proj_resp.json()["id"]

    task_resp = client.post(
        f"/api/v1/organizations/{org_id}/projects/{setup_project_id}/tasks",
        headers=_auth_header(token),
        json={"title": "Setup Task", "description": "setup"},
    )
    assert task_resp.status_code == 201, task_resp.text
    setup_task_id = task_resp.json()["id"]

    alerts_resp = client.get(
        f"/api/v1/organizations/{org_id}/alerts?project_id={setup_project_id}",
        headers=_auth_header(token),
    )
    assert alerts_resp.status_code == 200, alerts_resp.text
    alerts = alerts_resp.json()
    assert len(alerts) >= 1, "Expected baseline assessment to create an alert for alerts:manage check"
    setup_alert_id = alerts[0]["id"]

    # Adjust the user to the target role.
    if role_name != "ORGANIZATION_OWNER":
        with SessionLocal() as db:
            from app.models.rbac import User

            user = db.scalar(select(User).where(User.email == f"{role_name.lower()}@example.com"))
            assert user is not None
            if role_name == "PLATFORM_ADMIN":
                user.is_platform_admin = True
                db.commit()
            else:
                _set_role(db, user.id, org_id, role_name)

    # Re-login to obtain a fresh access token after role update.
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": f"{role_name.lower()}@example.com", "password": "StrongPass!123"},
    )
    assert login_resp.status_code == 200, login_resp.text
    token = login_resp.json()["access_token"]

    allowed = EXPECTED_PERMISSIONS[role_name]
    for perm, (method, url_tpl) in PERMISSION_ENDPOINTS.items():
        url = url_tpl.format(
            org_id=org_id,
            project_id=setup_project_id,
            task_id=setup_task_id,
            alert_id=setup_alert_id,
        )
        payload = None
        if perm == "organization:update":
            payload = {"industry": "FinTech"}
        elif perm == "projects:create":
            payload = {
                "name": "Demo Project",
                "code": "DP",
                "planned_start_date": "2023-01-01",
                "planned_end_date": "2023-12-31",
            }
        elif perm == "projects:update":
            payload = {"name": "Updated Setup Project"}
        elif perm == "tasks:create":
            payload = {"title": "Demo Task", "description": "test"}
        elif perm == "tasks:update":
            payload = {"title": "Updated Task"}
        elif perm == "alerts:manage":
            payload = {"status": "ACKNOWLEDGED"}

        resp = client.request(
            method,
            url,
            headers=_auth_header(token),
            json=payload,
        )
        if perm in allowed:
            assert resp.status_code in (200, 201), (
                f"{role_name} should allow {perm} ({method} {url}) but got {resp.status_code}: {resp.text}"
            )
        else:
            assert resp.status_code == 403, (
                f"{role_name} should be forbidden for {perm} ({method} {url}) but got {resp.status_code}: {resp.text}"
            )


def test_cross_organization_isolation(rbac_env) -> None:
    client, _ = rbac_env
    # Register two users in separate orgs.
    token_a, org_a, _ = _register_user(client, "alice@example.com", "OrgA")
    token_b, org_b, _ = _register_user(client, "bob@example.com", "OrgB")

    # Alice creates a project in OrgA.
    proj_a = client.post(
        f"/api/v1/organizations/{org_a}/projects",
        headers=_auth_header(token_a),
        json={
            "name": "Alice Project",
            "code": "AP",
            "planned_start_date": "2023-01-01",
            "planned_end_date": "2023-12-31",
        },
    )
    assert proj_a.status_code == 201, proj_a.text
    proj_a_id = proj_a.json()["id"]

    # Alice tries to list projects from OrgB - should be forbidden.
    resp = client.get(
        f"/api/v1/organizations/{org_b}/projects",
        headers=_auth_header(token_a),
    )
    assert resp.status_code == 403

    # Bob tries to create a project in OrgA - should be forbidden.
    resp = client.post(
        f"/api/v1/organizations/{org_a}/projects",
        headers=_auth_header(token_b),
        json={
            "name": "Cross",
            "code": "CR",
            "planned_start_date": "2023-01-01",
            "planned_end_date": "2023-12-31",
        },
    )
    assert resp.status_code == 403

    # Bob probing Alice's project under OrgB receives 404 (not leaked across tenants).
    probe = client.get(
        f"/api/v1/organizations/{org_b}/projects/{proj_a_id}",
        headers=_auth_header(token_b),
    )
    assert probe.status_code == 404
