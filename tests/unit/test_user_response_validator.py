import sys, os
sys.path.append(os.path.abspath('backend'))

import pytest
from app.schemas.auth import UserResponse, settings
from app.schemas.rbac import OrganizationMemberResponse

# Ensure we can toggle demo flag via monkeypatch fixture
@pytest.fixture(autouse=True)
def reset_demo_flag(monkeypatch):
    orig = settings.ENABLE_DEV_DEMO_ACCOUNTS
    yield
    monkeypatch.setattr(settings, 'ENABLE_DEV_DEMO_ACCOUNTS', orig)


def _demo_emails():
    return [
        'owner@projectpulse.local',
        'admin@projectpulse.local',
        'pm@projectpulse.local',
        'member@projectpulse.local',
        'viewer@projectpulse.local',
    ]

def test_userresponse_demo_allowed(monkeypatch):
    monkeypatch.setattr(settings, 'ENABLE_DEV_DEMO_ACCOUNTS', True)
    for email in _demo_emails():
        ur = UserResponse(
            id='dummy',
            email=email,
            full_name='Demo User',
            job_title='Developer',
            is_active=True,
            is_platform_admin=False,
            last_login_at=None,
            created_at='2023-01-01T00:00:00Z'
        )
        assert ur.email == email.lower()

def test_userresponse_unknown_local_fails(monkeypatch):
    monkeypatch.setattr(settings, 'ENABLE_DEV_DEMO_ACCOUNTS', True)
    with pytest.raises(ValueError):
        UserResponse(
            id='dummy',
            email='unknown@projectpulse.local',
            full_name='X',
            job_title='Y',
            is_active=True,
            is_platform_admin=False,
            last_login_at=None,
            created_at='2023-01-01T00:00:00Z'
        )

def test_userresponse_demo_disabled_fails(monkeypatch):
    monkeypatch.setattr(settings, 'ENABLE_DEV_DEMO_ACCOUNTS', False)
    with pytest.raises(ValueError):
        UserResponse(
            id='dummy',
            email='owner@projectpulse.local',
            full_name='X',
            job_title='Y',
            is_active=True,
            is_platform_admin=False,
            last_login_at=None,
            created_at='2023-01-01T00:00:00Z'
        )

def test_userresponse_normal_email(monkeypatch):
    monkeypatch.setattr(settings, 'ENABLE_DEV_DEMO_ACCOUNTS', False)
    ur = UserResponse(
        id='dummy',
        email='User@Example.com',
        full_name='X',
        job_title='Y',
        is_active=True,
        is_platform_admin=False,
        last_login_at=None,
        created_at='2023-01-01T00:00:00Z'
    )
    assert ur.email == 'user@example.com'

# OrganizationMemberResponse tests
def test_org_member_response_demo_allowed(monkeypatch):
    monkeypatch.setattr(settings, 'ENABLE_DEV_DEMO_ACCOUNTS', True)
    for email in _demo_emails():
        om = OrganizationMemberResponse(
            id='dummy',
            organization_id='org',
            user_id='uid',
            email=email,
            full_name='Demo',
            job_title='Dev',
            role_name='MEMBER',
            status='active',
            user_is_active=True,
            joined_at='2023-01-01T00:00:00Z'
        )
        assert om.email == email.lower()

def test_org_member_response_unknown_local_fails(monkeypatch):
    monkeypatch.setattr(settings, 'ENABLE_DEV_DEMO_ACCOUNTS', True)
    with pytest.raises(ValueError):
        OrganizationMemberResponse(
            id='dummy',
            organization_id='org',
            user_id='uid',
            email='bad@projectpulse.local',
            full_name='X',
            job_title='Y',
            role_name='MEMBER',
            status='active',
            user_is_active=True,
            joined_at='2023-01-01T00:00:00Z'
        )

def test_org_member_response_demo_disabled_fails(monkeypatch):
    monkeypatch.setattr(settings, 'ENABLE_DEV_DEMO_ACCOUNTS', False)
    with pytest.raises(ValueError):
        OrganizationMemberResponse(
            id='dummy',
            organization_id='org',
            user_id='uid',
            email='owner@projectpulse.local',
            full_name='X',
            job_title='Y',
            role_name='MEMBER',
            status='active',
            user_is_active=True,
            joined_at='2023-01-01T00:00:00Z'
        )

def test_org_member_response_normal_email(monkeypatch):
    monkeypatch.setattr(settings, 'ENABLE_DEV_DEMO_ACCOUNTS', False)
    om = OrganizationMemberResponse(
        id='dummy',
        organization_id='org',
        user_id='uid',
        email='Member@Example.com',
        full_name='X',
        job_title='Y',
        role_name='MEMBER',
        status='active',
        user_is_active=True,
        joined_at='2023-01-01T00:00:00Z'
    )
    assert om.email == 'member@example.com'
