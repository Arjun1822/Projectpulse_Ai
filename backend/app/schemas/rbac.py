"""Pydantic schemas for organizations, memberships, roles, permissions, and audit logs."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field, field_validator
from app.core.config import settings


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    industry: str = Field(default="Software Engineering", max_length=100)


class OrganizationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    industry: str | None = Field(default=None, min_length=2, max_length=100)
    settings_json: dict[str, Any] | None = None


class OrganizationResponse(BaseModel):
    id: str
    name: str
    slug: str
    industry: str
    settings_json: dict[str, Any]
    is_active: bool
    role_name: str | None = None
    permissions: list[str] = []
    created_at: datetime


class PermissionResponse(BaseModel):
    id: str
    code: str
    resource: str
    action: str
    description: str


class RoleResponse(BaseModel):
    id: str
    name: str
    scope: str
    description: str
    is_system: bool
    permissions: list[str]


class MemberInviteRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(default="Team Member", min_length=2, max_length=160)
    job_title: str = Field(default="Engineer", max_length=120)
    role_name: str = Field(min_length=2, max_length=64)
    initial_password: str | None = Field(default=None, min_length=8, max_length=128)


class MemberUpdateRequest(BaseModel):
    role_name: str | None = Field(default=None, max_length=64)
    status: str | None = Field(default=None, pattern="^(active|suspended|invited)$")
    is_active: bool | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    job_title: str | None = Field(default=None, min_length=2, max_length=120)


class OrganizationMemberResponse(BaseModel):
    id: str
    organization_id: str
    user_id: str
    email: str
    full_name: str
    job_title: str
    role_name: str
    status: str
    user_is_active: bool
    joined_at: datetime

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


class AuditLogResponse(BaseModel):
    id: str
    organization_id: str | None
    actor_user_id: str | None
    actor_email: str | None = None
    action: str
    resource_type: str
    resource_id: str | None
    details_json: dict[str, Any]
    ip_address: str | None
    created_at: datetime


class PaginatedAuditLogsResponse(BaseModel):
    items: list[AuditLogResponse]
    total: int
    page: int
    page_size: int
