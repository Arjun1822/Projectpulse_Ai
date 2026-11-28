"""Unit tests for RBAC role hierarchy policies, security helpers, and baseline risk scoring."""

from __future__ import annotations

from app.core.rbac import (
    ALL_PERMISSION_CODES,
    ROLE_DEFINITIONS,
    RoleName,
    can_actor_manage_target_role,
)
from app.core.security import hash_password, hash_token, verify_password
from app.services.risk_baseline_service import classify_risk_score, score_features_baseline


def test_role_definitions_contain_all_six_roles_and_twenty_six_permissions() -> None:
    assert len(ALL_PERMISSION_CODES) == 26
    assert set(ROLE_DEFINITIONS.keys()) == set(RoleName)
    assert ROLE_DEFINITIONS[RoleName.PLATFORM_ADMIN]["permissions"] == set(ALL_PERMISSION_CODES)
    assert ROLE_DEFINITIONS[RoleName.ORGANIZATION_OWNER]["permissions"] == set(ALL_PERMISSION_CODES)
    assert "roles:assign" not in ROLE_DEFINITIONS[RoleName.PROJECT_MANAGER]["permissions"]
    assert "projects:create" not in ROLE_DEFINITIONS[RoleName.TEAM_MEMBER]["permissions"]
    assert "tasks:update" not in ROLE_DEFINITIONS[RoleName.VIEWER]["permissions"]


def test_can_actor_manage_target_role_hierarchy() -> None:
    assert can_actor_manage_target_role(
        RoleName.PLATFORM_ADMIN.value, None, RoleName.PLATFORM_ADMIN.value, is_platform_admin=True
    )[0]
    assert not can_actor_manage_target_role(
        RoleName.ORGANIZATION_OWNER.value, None, RoleName.PLATFORM_ADMIN.value
    )[0]
    assert can_actor_manage_target_role(
        RoleName.ORGANIZATION_OWNER.value,
        RoleName.ORGANIZATION_ADMIN.value,
        RoleName.PROJECT_MANAGER.value,
    )[0]
    assert not can_actor_manage_target_role(
        RoleName.ORGANIZATION_ADMIN.value,
        RoleName.TEAM_MEMBER.value,
        RoleName.ORGANIZATION_OWNER.value,
    )[0]
    assert not can_actor_manage_target_role(
        RoleName.ORGANIZATION_ADMIN.value,
        RoleName.ORGANIZATION_OWNER.value,
        None,
    )[0]
    assert not can_actor_manage_target_role(
        RoleName.PROJECT_MANAGER.value,
        RoleName.TEAM_MEMBER.value,
        RoleName.VIEWER.value,
    )[0]


def test_password_and_token_hashing_utilities() -> None:
    hashed = hash_password("Secret!123")
    assert hashed != "Secret!123"
    assert verify_password("Secret!123", hashed)
    assert not verify_password("Wrong!123", hashed)
    assert hash_token("abc") == hash_token("abc")
    assert len(hash_token("abc")) == 64


def test_baseline_risk_scoring_bounds_and_levels() -> None:
    low_features = {
        "planned_progress": 50.0,
        "actual_progress": 60.0,
        "progress_deviation": 10.0,
        "overdue_task_ratio": 0.0,
        "blocked_task_ratio": 0.0,
        "team_capacity_ratio": 1.2,
        "sprint_completion_rate": 0.95,
        "scope_change_count": 0.0,
        "previous_release_slip_rate": 0.05,
    }
    prob_low, score_low, lvl_low, drivers_low = score_features_baseline(low_features)
    assert 0.0 <= prob_low <= 1.0
    assert 0 <= score_low < 40
    assert lvl_low == "LOW"
    assert len(drivers_low) == 7

    high_features = {
        "planned_progress": 80.0,
        "actual_progress": 35.0,
        "progress_deviation": -45.0,
        "overdue_task_ratio": 0.5,
        "blocked_task_ratio": 0.4,
        "team_capacity_ratio": 0.65,
        "sprint_completion_rate": 0.35,
        "scope_change_count": 6.0,
        "previous_release_slip_rate": 0.6,
    }
    _, score_high, lvl_high, _ = score_features_baseline(high_features)
    assert score_high >= 75
    assert lvl_high in {"HIGH", "CRITICAL"}
    assert classify_risk_score(85) == "CRITICAL"


def test_settings_rejects_dev_demo_accounts_in_production() -> None:
    import pytest
    from app.core.config import Settings

    with pytest.raises(ValueError, match="ENABLE_DEV_DEMO_ACCOUNTS"):
        Settings(
            _env_file=None,
            APP_ENV="production",
            SECRET_KEY="a-very-long-production-secret-key-at-least-32-chars",
            ENABLE_DEV_DEMO_ACCOUNTS=True,
        )
