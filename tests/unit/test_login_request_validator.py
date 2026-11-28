import sys, os
# Ensure the backend package is on the import path
sys.path.append(os.path.abspath('backend'))

import pytest
from app.schemas.auth import LoginRequest, settings

# Helper to reset demo flag after each test
@pytest.fixture(autouse=True)
def reset_demo_flag(monkeypatch):
    # Preserve original value
    original = settings.ENABLE_DEV_DEMO_ACCOUNTS
    yield
    monkeypatch.setattr(settings, "ENABLE_DEV_DEMO_ACCOUNTS", original)


def test_demo_addresses_allowed(monkeypatch):
    monkeypatch.setattr(settings, "ENABLE_DEV_DEMO_ACCOUNTS", True)
    demo_emails = [
        "owner@projectpulse.local",
        "admin@projectpulse.local",
        "pm@projectpulse.local",
        "member@projectpulse.local",
        "viewer@projectpulse.local",
    ]
    for email in demo_emails:
        req = LoginRequest(email=email, password="demo_password")
        assert req.email == email.lower()


def test_unknown_local_rejected(monkeypatch):
    monkeypatch.setattr(settings, "ENABLE_DEV_DEMO_ACCOUNTS", True)
    with pytest.raises(ValueError):
        LoginRequest(email="unknown@projectpulse.local", password="pwd")


def test_invalid_email_rejected(monkeypatch):
    monkeypatch.setattr(settings, "ENABLE_DEV_DEMO_ACCOUNTS", False)
    with pytest.raises(ValueError):
        LoginRequest(email="not-an-email", password="pwd")


def test_local_when_demo_disabled(monkeypatch):
    monkeypatch.setattr(settings, "ENABLE_DEV_DEMO_ACCOUNTS", False)
    with pytest.raises(ValueError):
        LoginRequest(email="owner@projectpulse.local", password="pwd")


def test_normal_email_pass(monkeypatch):
    monkeypatch.setattr(settings, "ENABLE_DEV_DEMO_ACCOUNTS", False)
    req = LoginRequest(email="User@Example.Com", password="pwd")
    # Should be normalized to lowercase
    assert req.email == "user@example.com"
