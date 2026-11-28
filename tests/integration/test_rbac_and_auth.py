"""Comprehensive integration tests for authentication, JWT rotation, multi-tenant isolation, and 6-role RBAC."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.main as main_module
from app.core.rbac import RoleName
from app.core.security import create_access_token, create_refresh_token, hash_password
from app.database.base import Base
from app.database.session import get_db
from app.models.project import Project
from app.models.rbac import Organization, OrganizationMember, Role, User
from app.services.rbac_service import seed_rbac_defaults


@pytest.fixture()
def rbac_env(monkeypatch) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    """Spin up an isolated in-memory SQLite DB wired into FastAPI TestClient."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    with TestingSessionLocal() as db:
        seed_rbac_defaults(db)

    def _override_get_db() -> Iterator[Session]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(main_module, "SessionLocal", TestingSessionLocal)
    app = main_module.create_app()
    app.dependency_overrides[get_db] = _override_get_db

    with TestClient(app) as client:
        yield client, TestingSessionLocal

    app.dependency_overrides.clear()
    engine.dispose()


def _register_user(
    client: TestClient,
    *,
    email: str,
    org_name: str,
    full_name: str = "Alice Owner",
    password: str = "StrongPass!123",
) -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": full_name,
            "job_title": "Engineering Lead",
            "organization_name": org_name,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_auth_lifecycle_refresh_rotation_logout_and_password_reset(rbac_env) -> None:
    client, _ = rbac_env

    # Register + duplicate guard
    reg = _register_user(client, email="owner1@example.com", org_name="Alpha Corp")
    access = reg["access_token"]
    refresh = reg["refresh_token"]
    assert reg["memberships"][0]["role_name"] == RoleName.ORGANIZATION_OWNER.value

    dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner1@example.com",
            "password": "StrongPass!123",
            "full_name": "Dup",
            "organization_name": "Alpha Dup",
        },
    )
    assert dup.status_code == 409

    # Bad password login denied
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner1@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # /auth/me GET + PATCH
    me = client.get("/api/v1/auth/me", headers=_auth_header(access))
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "owner1@example.com"

    upd = client.patch(
        "/api/v1/auth/me",
        headers=_auth_header(access),
        json={"full_name": "Alice Updated", "job_title": "VP Engineering"},
    )
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Alice Updated"

    # Refresh token rotation: succeeds once, reusing old refresh token fails
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert refreshed.status_code == 200
    new_refresh = refreshed.json()["refresh_token"]
    assert new_refresh != refresh

    reuse_old = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert reuse_old.status_code == 401

    # Logout revokes current refresh token
    logged_out = client.post(
        "/api/v1/auth/logout",
        headers=_auth_header(refreshed.json()["access_token"]),
        json={"refresh_token": new_refresh},
    )
    assert logged_out.status_code == 200

    reuse_revoked = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert reuse_revoked.status_code == 401

    # Expired token rejected
    expired_access = create_access_token(
        subject_user_id=reg["user"]["id"],
        email="owner1@example.com",
        is_platform_admin=False,
        expires_delta=timedelta(seconds=-5),
    )
    exp_resp = client.get("/api/v1/auth/me", headers=_auth_header(expired_access))
    assert exp_resp.status_code == 401

    # Forgot + reset password flow
    forgot = client.post("/api/v1/auth/forgot-password", json={"email": "owner1@example.com"})
    assert forgot.status_code == 200
    reset_tok = forgot.json()["reset_token_preview"]
    assert reset_tok is not None

    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_tok, "new_password": "BrandNewPass!456"},
    )
    assert reset.status_code == 200

    # Single-use reset token cannot be reused
    reset_again = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_tok, "new_password": "AnotherPass!789"},
    )
    assert reset_again.status_code == 400

    # New password logs in; old password rejected
    old_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "owner1@example.com", "password": "StrongPass!123"},
    )
    assert old_pw.status_code == 401
    new_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "owner1@example.com", "password": "BrandNewPass!456"},
    )
    assert new_pw.status_code == 200


def test_rbac_six_roles_boundaries_project_scoping_and_tenant_isolation(rbac_env) -> None:
    client, SessionLocal = rbac_env

    # Org 1 owned by Owner1
    reg1 = _register_user(client, email="owner1@org1.com", org_name="Org One")
    org1_id = reg1["memberships"][0]["organization_id"]
    owner1_headers = _auth_header(reg1["access_token"])

    # Org 2 owned by Owner2
    reg2 = _register_user(client, email="owner2@org2.com", org_name="Org Two")
    org2_id = reg2["memberships"][0]["organization_id"]
    owner2_headers = _auth_header(reg2["access_token"])

    # Owner1 invites OrgAdmin, PM, TeamMember, Viewer
    members_to_add = [
        ("admin@org1.com", "Org Admin", RoleName.ORGANIZATION_ADMIN.value, "AdminPass!123"),
        ("pm@org1.com", "Project Mgr", RoleName.PROJECT_MANAGER.value, "PmPass!123"),
        ("member@org1.com", "Team Member", RoleName.TEAM_MEMBER.value, "MemPass!123"),
        ("viewer@org1.com", "Read Viewer", RoleName.VIEWER.value, "ViewPass!123"),
    ]
    user_ids: dict[str, str] = {"owner1": reg1["user"]["id"]}
    for email, name, role, pwd in members_to_add:
        r = client.post(
            f"/api/v1/organizations/{org1_id}/members",
            headers=owner1_headers,
            json={
                "email": email,
                "full_name": name,
                "role_name": role,
                "initial_password": pwd,
            },
        )
        assert r.status_code == 201, r.text
        user_ids[role] = r.json()["user_id"]

    # Login helper
    def login(email: str, pwd: str) -> dict[str, str]:
        resp = client.post("/api/v1/auth/login", json={"email": email, "password": pwd})
        assert resp.status_code == 200, resp.text
        return _auth_header(resp.json()["access_token"])

    admin_headers = login("admin@org1.com", "AdminPass!123")
    pm_headers = login("pm@org1.com", "PmPass!123")
    member_headers = login("member@org1.com", "MemPass!123")
    viewer_headers = login("viewer@org1.com", "ViewPass!123")

    # 1. Privilege-escalation boundaries for ORGANIZATION_ADMIN
    # Admin CANNOT promote PM to ORGANIZATION_OWNER
    esc1 = client.patch(
        f"/api/v1/organizations/{org1_id}/members/{user_ids[RoleName.PROJECT_MANAGER.value]}",
        headers=admin_headers,
        json={"role_name": RoleName.ORGANIZATION_OWNER.value},
    )
    assert esc1.status_code == 403

    # Admin CANNOT deactivate or alter ORGANIZATION_OWNER
    esc2 = client.patch(
        f"/api/v1/organizations/{org1_id}/members/{user_ids['owner1']}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert esc2.status_code == 403

    esc3 = client.delete(
        f"/api/v1/organizations/{org1_id}/members/{user_ids['owner1']}",
        headers=admin_headers,
    )
    assert esc3.status_code == 403

    # Owner CAN still view audit logs recording member additions
    audits = client.get(f"/api/v1/organizations/{org1_id}/audit-logs", headers=owner1_headers)
    assert audits.status_code == 200
    assert audits.json()["total"] >= 5

    # 2. PM permissions + project isolation
    now = datetime.now(timezone.utc)
    proj_assigned = client.post(
        f"/api/v1/organizations/{org1_id}/projects",
        headers=pm_headers,
        json={
            "code": "ALPHA-1",
            "name": "Assigned Alpha Project",
            "planned_start_date": (now - timedelta(days=10)).isoformat(),
            "planned_end_date": (now + timedelta(days=20)).isoformat(),
        },
    )
    assert proj_assigned.status_code == 201, proj_assigned.text
    proj_assigned_id = proj_assigned.json()["id"]

    # Owner creates a restricted project NOT assigned to PM/Member/Viewer
    proj_secret = client.post(
        f"/api/v1/organizations/{org1_id}/projects",
        headers=owner1_headers,
        json={
            "code": "SECRET-9",
            "name": "Confidential M&A Project",
            "planned_start_date": (now - timedelta(days=5)).isoformat(),
            "planned_end_date": (now + timedelta(days=25)).isoformat(),
        },
    )
    assert proj_secret.status_code == 201
    proj_secret_id = proj_secret.json()["id"]

    # Assign TeamMember & Viewer ONLY to ALPHA-1
    for uid, role in [
        (user_ids[RoleName.TEAM_MEMBER.value], "TEAM_MEMBER"),
        (user_ids[RoleName.VIEWER.value], "VIEWER"),
    ]:
        assign_res = client.post(
            f"/api/v1/organizations/{org1_id}/projects/{proj_assigned_id}/members",
            headers=pm_headers,
            json={"user_id": uid, "project_role": role},
        )
        assert assign_res.status_code == 201

    # Restricted project must be hidden and 403 for PM, TEAM_MEMBER, VIEWER
    for h in (pm_headers, member_headers, viewer_headers):
        assert client.get(f"/api/v1/organizations/{org1_id}/projects/{proj_secret_id}", headers=h).status_code == 403
        listed_codes = {
            p["code"]
            for p in client.get(f"/api/v1/organizations/{org1_id}/projects", headers=h).json()["items"]
        }
        assert "SECRET-9" not in listed_codes
        assert "ALPHA-1" in listed_codes

    # 3. Granular permission checks on PM / TEAM_MEMBER / VIEWER
    # PM cannot delete project or read audit logs or invite users
    assert client.delete(f"/api/v1/organizations/{org1_id}/projects/{proj_assigned_id}", headers=pm_headers).status_code == 403
    assert client.get(f"/api/v1/organizations/{org1_id}/audit-logs", headers=pm_headers).status_code == 403
    assert (
        client.post(
            f"/api/v1/organizations/{org1_id}/members",
            headers=pm_headers,
            json={"email": "x@y.com", "full_name": "X", "role_name": RoleName.VIEWER.value},
        ).status_code
        == 403
    )

    # Team Member cannot create projects or assign tasks to others, CAN create own task
    assert (
        client.post(
            f"/api/v1/organizations/{org1_id}/projects",
            headers=member_headers,
            json={
                "code": "NOPE-1",
                "name": "Unauthorized Project",
                "planned_start_date": now.isoformat(),
                "planned_end_date": (now + timedelta(days=5)).isoformat(),
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/organizations/{org1_id}/projects/{proj_assigned_id}/tasks",
            headers=member_headers,
            json={"title": "Assign Someone Else", "assignee_user_id": user_ids[RoleName.PROJECT_MANAGER.value]},
        ).status_code
        == 403
    )
    own_task = client.post(
        f"/api/v1/organizations/{org1_id}/projects/{proj_assigned_id}/tasks",
        headers=member_headers,
        json={"title": "Implement RBAC Guard", "priority": "HIGH"},
    )
    assert own_task.status_code == 201
    own_task_id = own_task.json()["id"]

    # Viewer is strictly read-only: cannot create/edit/delete projects, cannot mutate tasks, predict, simulate, or export CSV
    assert (
        client.post(
            f"/api/v1/organizations/{org1_id}/projects",
            headers=viewer_headers,
            json={
                "code": "VIEW-NO",
                "name": "Viewer Create Attempt",
                "planned_start_date": now.isoformat(),
                "planned_end_date": (now + timedelta(days=5)).isoformat(),
            },
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/organizations/{org1_id}/projects/{proj_assigned_id}",
            headers=viewer_headers,
            json={"name": "Viewer Edit Attempt"},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/organizations/{org1_id}/projects/{proj_assigned_id}",
            headers=viewer_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/organizations/{org1_id}/projects/{proj_assigned_id}/tasks",
            headers=viewer_headers,
            json={"title": "Viewer Task"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/organizations/{org1_id}/projects/{proj_assigned_id}/tasks/{own_task_id}",
            headers=viewer_headers,
            json={"status": "DONE"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/organizations/{org1_id}/projects/{proj_assigned_id}/predict",
            headers=viewer_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/organizations/{org1_id}/projects/{proj_assigned_id}/simulate",
            headers=viewer_headers,
            json={},
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/organizations/{org1_id}/reports/projects/{proj_assigned_id}?format=csv",
            headers=viewer_headers,
        ).status_code
        == 403
    )
    # Viewer CAN read assigned project JSON report
    assert (
        client.get(
            f"/api/v1/organizations/{org1_id}/reports/projects/{proj_assigned_id}?format=json",
            headers=viewer_headers,
        ).status_code
        == 200
    )

    # 4. Cross-organization tenant isolation
    assert client.get(f"/api/v1/organizations/{org2_id}/projects", headers=owner1_headers).status_code == 403
    assert client.get(f"/api/v1/organizations/{org1_id}/projects", headers=owner2_headers).status_code == 403

    # Create project in Org2, ensure Org1 Owner gets 404 when probing it under org1_id
    proj2 = client.post(
        f"/api/v1/organizations/{org2_id}/projects",
        headers=owner2_headers,
        json={
            "code": "TWO-1",
            "name": "Org Two Project",
            "planned_start_date": now.isoformat(),
            "planned_end_date": (now + timedelta(days=10)).isoformat(),
        },
    )
    assert proj2.status_code == 201
    proj2_id = proj2.json()["id"]
    assert client.get(f"/api/v1/organizations/{org1_id}/projects/{proj2_id}", headers=owner1_headers).status_code == 404

    # 5. PLATFORM_ADMIN multi-org access + deactivation check
    with SessionLocal() as db:
        platform_admin = User(
            email="platform@projectpulse.ai",
            full_name="Platform Superadmin",
            password_hash=hash_password("SuperAdmin!123"),
            is_active=True,
            is_platform_admin=True,
        )
        db.add(platform_admin)
        db.commit()

    pa_headers = login("platform@projectpulse.ai", "SuperAdmin!123")
    pa_orgs = client.get("/api/v1/organizations", headers=pa_headers)
    assert pa_orgs.status_code == 200
    assert {o["id"] for o in pa_orgs.json()} >= {org1_id, org2_id}
    assert client.get(f"/api/v1/organizations/{org2_id}/audit-logs", headers=pa_headers).status_code == 200

    # Deactivate viewer -> token access rejected with 403
    deact = client.patch(
        f"/api/v1/organizations/{org1_id}/members/{user_ids[RoleName.VIEWER.value]}",
        headers=owner1_headers,
        json={"is_active": False},
    )
    assert deact.status_code == 200
    assert client.get("/api/v1/auth/me", headers=viewer_headers).status_code == 403


def test_demo_status_endpoint_respects_environment_flags(rbac_env, monkeypatch) -> None:
    client, _ = rbac_env
    import app.api.v1.endpoints.auth as auth_ep

    monkeypatch.setattr(auth_ep.settings, "APP_ENV", "development")
    monkeypatch.setattr(auth_ep.settings, "ENABLE_DEV_DEMO_ACCOUNTS", True)
    r_on = client.get("/api/v1/auth/demo-status")
    assert r_on.status_code == 200
    assert r_on.json() == {"enabled": True}

    monkeypatch.setattr(auth_ep.settings, "ENABLE_DEV_DEMO_ACCOUNTS", False)
    r_off = client.get("/api/v1/auth/demo-status")
    assert r_off.status_code == 200
    assert r_off.json() == {"enabled": False}

    monkeypatch.setattr(auth_ep.settings, "APP_ENV", "production")
    monkeypatch.setattr(auth_ep.settings, "ENABLE_DEV_DEMO_ACCOUNTS", True)
    r_prod = client.get("/api/v1/auth/demo-status")
    assert r_prod.status_code == 200
    assert r_prod.json() == {"enabled": False}
