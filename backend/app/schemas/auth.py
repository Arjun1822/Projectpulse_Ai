"""Pydantic schemas for authentication, tokens, and user profiles."""

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator
from ..core.config import settings


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    job_title: str = Field(default="Project Manager", max_length=120)
    organization_name: str = Field(min_length=2, max_length=160)


class LoginRequest(BaseModel):
    email: str
    password: str = Field(min_length=1, max_length=128)

    @field_validator('email', mode='before')
    @classmethod
    def email_validator(cls, v: str) -> str:
        # Normalise case early
        email = v.strip().lower()
        # Check for .local domain
        if email.endswith('.local'):
            # Development demo accounts must be explicitly enabled
            if not settings.ENABLE_DEV_DEMO_ACCOUNTS:
                raise ValueError('Demo accounts are disabled in this environment')
            allowed = {
                'owner@projectpulse.local',
                'admin@projectpulse.local',
                'pm@projectpulse.local',
                'member@projectpulse.local',
                'viewer@projectpulse.local',
            }
            if email not in allowed:
                raise ValueError('Invalid demo email address')
            return email
        # Validate normal email address using EmailStr
        from pydantic import TypeAdapter, EmailStr
        return TypeAdapter(EmailStr).validate_python(email)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class LogoutRequest(BaseModel):
    refresh_token: str | None = None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16)
    new_password: str = Field(min_length=8, max_length=128)


class UpdateProfileRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    job_title: str | None = Field(default=None, min_length=2, max_length=120)


class MembershipSummary(BaseModel):
    organization_id: str
    organization_name: str
    organization_slug: str
    role_name: str
    status: str
    permissions: list[str]


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    job_title: str
    is_active: bool
    is_platform_admin: bool
    last_login_at: datetime | None
    created_at: datetime

    @field_validator('email', mode='before')
    @classmethod
    def email_validator(cls, v: str) -> str:
        email = v.strip().lower()
        if email.endswith('.local'):
            if not settings.ENABLE_DEV_DEMO_ACCOUNTS:
                raise ValueError('Demo accounts are disabled in this environment')
            allowed = {
                'owner@projectpulse.local',
                'admin@projectpulse.local',
                'pm@projectpulse.local',
                'member@projectpulse.local',
                'viewer@projectpulse.local',
            }
            if email not in allowed:
                raise ValueError('Invalid demo email address')
            return email
        from pydantic import TypeAdapter, EmailStr
        return TypeAdapter(EmailStr).validate_python(email)


class AuthTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: UserResponse
    memberships: list[MembershipSummary]


class CurrentUserResponse(BaseModel):
    user: UserResponse
    memberships: list[MembershipSummary]


class ForgotPasswordResponse(BaseModel):
    message: str
    reset_token_preview: str | None = None
