# tests/integration/test_auth_security.py
"""Authentication-security integration tests.

Covers login, invalid/unknown credentials, malformed/expired access and refresh
tokens, refresh rotation, logout/revocation, password-reset flow, demo-account
validation, unknown `.local` rejection, and deactivated-account handling.
"""

from __future__ import annotations

from datetime import timedelta

from tests.integration.test_rbac_and_auth import rbac_env  # noqa: F401


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_login_and_invalid_credentials(rbac_env) -> None:
    client, _ = rbac_env
    # Register a user.
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "user1@example.com",
            "password": "StrongPass!123",
            "full_name": "User One",
            "job_title": "Engineer",
            "organization_name": "TestOrg",
        },
    )
    assert reg.status_code == 201, reg.text

    # Successful login.
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "user1@example.com", "password": "StrongPass!123"},
    )
    assert login.status_code == 200, login.text
    data = login.json()
    assert "access_token" in data and "refresh_token" in data

    # Invalid password.
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "user1@example.com", "password": "WrongPass"},
    )
    assert bad.status_code == 401

    # Unknown user.
    unknown = client.post(
        "/api/v1/auth/login",
        json={"email": "nonexistent@example.com", "password": "StrongPass!123"},
    )
    assert unknown.status_code == 401


def test_malformed_and_expired_tokens(rbac_env) -> None:
    client, _ = rbac_env
    # Register and login.
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "user2@example.com",
            "password": "StrongPass!123",
            "full_name": "User Two",
            "job_title": "Engineer",
            "organization_name": "Org2",
        },
    )
    assert reg.status_code == 201, reg.text
    user_id = reg.json()["user"]["id"]

    # Unauthenticated request returns 401.
    no_auth = client.get("/api/v1/auth/me")
    assert no_auth.status_code == 401

    # Malformed token returns 401 Unauthorized.
    resp = client.get("/api/v1/auth/me", headers=_auth_header("not-a-token"))
    assert resp.status_code == 401

    # Expired access token returns 401 Unauthorized.
    from app.core.security import create_access_token

    expired = create_access_token(
        subject_user_id=user_id,
        email="user2@example.com",
        is_platform_admin=False,
        expires_delta=timedelta(seconds=-5),
    )
    resp = client.get("/api/v1/auth/me", headers=_auth_header(expired))
    assert resp.status_code == 401


def test_refresh_rotation_and_logout(rbac_env) -> None:
    client, _ = rbac_env
    # Register and login.
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "user3@example.com",
            "password": "StrongPass!123",
            "full_name": "User Three",
            "job_title": "Engineer",
            "organization_name": "Org3",
        },
    )
    assert reg.status_code == 201, reg.text
    user_id = reg.json()["user"]["id"]

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "user3@example.com", "password": "StrongPass!123"},
    )
    assert login.status_code == 200, login.text
    data = login.json()
    access, refresh = data["access_token"], data["refresh_token"]

    # Invalid / malformed refresh token fails with 401.
    invalid_refresh = client.post("/api/v1/auth/refresh", json={"refresh_token": "not-a-valid-refresh-token"})
    assert invalid_refresh.status_code == 401

    # Passing an access token as a refresh token fails with 401.
    wrong_type = client.post("/api/v1/auth/refresh", json={"refresh_token": access})
    assert wrong_type.status_code == 401

    # Expired refresh token fails with 401.
    from app.core.security import create_refresh_token

    expired_refresh, _, _ = create_refresh_token(
        subject_user_id=user_id,
        expires_delta=timedelta(seconds=-5),
    )
    exp_refresh_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": expired_refresh})
    assert exp_refresh_resp.status_code == 401

    # Refresh succeeds and rotates token.
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert refreshed.status_code == 200
    new_refresh = refreshed.json()["refresh_token"]
    assert new_refresh != refresh

    # Reusing old refresh token fails.
    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert reuse.status_code == 401

    # Logout revokes current refresh token.
    logout = client.post(
        "/api/v1/auth/logout",
        headers=_auth_header(refreshed.json()["access_token"]),
        json={"refresh_token": new_refresh},
    )
    assert logout.status_code == 200

    # Using revoked refresh token fails.
    after = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert after.status_code == 401


def test_password_reset_flow(rbac_env) -> None:
    client, _ = rbac_env
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "user4@example.com",
            "password": "StrongPass!123",
            "full_name": "User Four",
            "job_title": "Engineer",
            "organization_name": "Org4",
        },
    )
    assert reg.status_code == 201, reg.text

    forgot = client.post("/api/v1/auth/forgot-password", json={"email": "user4@example.com"})
    assert forgot.status_code == 200
    reset_token = forgot.json()["reset_token_preview"]
    assert reset_token

    # Reset password.
    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "NewPass!456"},
    )
    assert reset.status_code == 200

    # Reusing the same reset token fails.
    reuse_reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "AnotherPass!789"},
    )
    assert reuse_reset.status_code == 400

    # Old password no longer works.
    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "user4@example.com", "password": "StrongPass!123"},
    )
    assert old_login.status_code == 401

    # New password works.
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "user4@example.com", "password": "NewPass!456"},
    )
    assert new_login.status_code == 200


def test_demo_account_validation_and_local_rejection(rbac_env, monkeypatch) -> None:
    client, SessionLocal = rbac_env
    import app.schemas.auth as auth_schemas

    # Patch the exact settings object used by LoginRequest/UserResponse validators.
    monkeypatch.setattr(auth_schemas.settings, "ENABLE_DEV_DEMO_ACCOUNTS", True)

    # Seed demo user with proper password hash.
    from app.core.security import hash_password
    from app.models.rbac import User

    with SessionLocal() as db:
        demo_user = User(
            email="viewer@projectpulse.local",
            password_hash=hash_password("PulseDev!2026"),
            is_active=True,
            is_platform_admin=False,
            full_name="Viewer",
            job_title="Viewer",
        )
        db.add(demo_user)
        db.commit()

    # Wrong password for demo account must still be rejected (401).
    bad_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@projectpulse.local", "password": "WrongPassword"},
    )
    assert bad_pw.status_code == 401

    # Login with seeded demo address and correct password succeeds (200).
    demo_login = client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@projectpulse.local", "password": "PulseDev!2026"},
    )
    assert demo_login.status_code == 200

    # Unknown .local address is rejected by schema validation (422) even when demo mode is enabled.
    unknown = client.post(
        "/api/v1/auth/login",
        json={"email": "unknown@projectpulse.local", "password": "any"},
    )
    assert unknown.status_code == 422

    # Disable demo mode and expect 422 for reserved .local address.
    monkeypatch.setattr(auth_schemas.settings, "ENABLE_DEV_DEMO_ACCOUNTS", False)
    disabled = client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@projectpulse.local", "password": "PulseDev!2026"},
    )
    assert disabled.status_code == 422


def test_deactivated_account_cannot_login(rbac_env) -> None:
    client, SessionLocal = rbac_env
    # Register a user.
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "deact@example.com",
            "password": "StrongPass!123",
            "full_name": "Deact User",
            "job_title": "Engineer",
            "organization_name": "OrgDeact",
        },
    )
    assert reg.status_code == 201, reg.text
    access_token = reg.json()["access_token"]

    # Deactivate via DB.
    from sqlalchemy import select
    from app.models.rbac import User

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "deact@example.com"))
        assert user is not None
        user.is_active = False
        db.commit()

    # Login should now be 403 Forbidden.
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "deact@example.com", "password": "StrongPass!123"},
    )
    assert resp.status_code == 403

    # Existing access token must also be rejected with 403 Forbidden.
    me_resp = client.get("/api/v1/auth/me", headers=_auth_header(access_token))
    assert me_resp.status_code == 403
