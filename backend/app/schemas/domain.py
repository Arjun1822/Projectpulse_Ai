"""Pydantic schemas for projects, tasks, sprints, resources, risk analytics, alerts, and reports."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=180)
    description: str = Field(default="", max_length=4000)
    project_type: str = Field(default="web_app", max_length=64)
    methodology: str = Field(default="agile_scrum", max_length=64)
    planned_start_date: datetime
    planned_end_date: datetime
    planned_budget: float = Field(default=120000.0, ge=0)
    planned_progress: float = Field(default=0.0, ge=0, le=100)
    actual_progress: float = Field(default=0.0, ge=0, le=100)
    previous_release_slip_rate: float = Field(default=0.1, ge=0, le=1)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=4000)
    project_type: str | None = Field(default=None, max_length=64)
    methodology: str | None = Field(default=None, max_length=64)
    status: str | None = Field(default=None, max_length=32)
    planned_end_date: datetime | None = None
    actual_end_date: datetime | None = None
    planned_progress: float | None = Field(default=None, ge=0, le=100)
    actual_progress: float | None = Field(default=None, ge=0, le=100)
    planned_budget: float | None = Field(default=None, ge=0)
    actual_cost_to_date: float | None = Field(default=None, ge=0)


class ProjectResponse(BaseModel):
    id: str
    organization_id: str
    owner_user_id: str | None
    code: str
    name: str
    description: str
    project_type: str
    methodology: str
    status: str
    planned_start_date: datetime
    planned_end_date: datetime
    actual_end_date: datetime | None
    planned_progress: float
    actual_progress: float
    planned_budget: float
    actual_cost_to_date: float
    previous_release_slip_rate: float
    latest_risk_score: int | None = None
    latest_risk_level: str | None = None
    open_tasks_count: int = 0
    overdue_tasks_count: int = 0
    created_at: datetime
    updated_at: datetime


class PaginatedProjectsResponse(BaseModel):
    items: list[ProjectResponse]
    total: int
    page: int
    page_size: int


class ProjectMemberAssignRequest(BaseModel):
    user_id: str
    project_role: str = Field(default="TEAM_MEMBER", max_length=64)


class ProjectMemberResponse(BaseModel):
    id: str
    project_id: str
    user_id: str
    email: str
    full_name: str
    project_role: str
    created_at: datetime


class SprintCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    sprint_number: int = Field(default=1, ge=1)
    start_date: datetime
    end_date: datetime
    planned_points: int = Field(default=30, ge=1)
    completed_points: int = Field(default=0, ge=0)
    status: str = Field(default="ACTIVE", max_length=32)


class SprintUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    planned_points: int | None = Field(default=None, ge=1)
    completed_points: int | None = Field(default=None, ge=0)
    status: str | None = Field(default=None, max_length=32)


class SprintResponse(BaseModel):
    id: str
    organization_id: str
    project_id: str
    name: str
    sprint_number: int
    start_date: datetime
    end_date: datetime
    planned_points: int
    completed_points: int
    status: str
    created_at: datetime


class ResourceCreate(BaseModel):
    user_id: str | None = None
    member_name: str = Field(min_length=2, max_length=140)
    role_title: str = Field(default="Software Engineer", max_length=100)
    weekly_capacity_hours: float = Field(default=40.0, gt=0)
    allocated_hours: float = Field(default=32.0, ge=0)


class ResourceUpdate(BaseModel):
    role_title: str | None = Field(default=None, max_length=100)
    weekly_capacity_hours: float | None = Field(default=None, gt=0)
    allocated_hours: float | None = Field(default=None, ge=0)


class ResourceResponse(BaseModel):
    id: str
    organization_id: str
    project_id: str
    user_id: str | None
    member_name: str
    role_title: str
    weekly_capacity_hours: float
    allocated_hours: float
    utilization_pct: float
    created_at: datetime


class TaskCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=4000)
    sprint_id: str | None = None
    assignee_user_id: str | None = None
    task_type: str = Field(default="story", max_length=32)
    priority: str = Field(default="MEDIUM", max_length=32)
    status: str = Field(default="TODO", max_length=32)
    story_points: int = Field(default=3, ge=1, le=50)
    is_scope_change: bool = False
    due_date: datetime | None = None


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    sprint_id: str | None = None
    assignee_user_id: str | None = None
    priority: str | None = Field(default=None, max_length=32)
    status: str | None = Field(default=None, max_length=32)
    story_points: int | None = Field(default=None, ge=1, le=50)
    due_date: datetime | None = None


class TaskResponse(BaseModel):
    id: str
    organization_id: str
    project_id: str
    sprint_id: str | None
    assignee_user_id: str | None
    assignee_name: str | None = None
    title: str
    description: str
    task_type: str
    priority: str
    status: str
    story_points: int
    is_scope_change: bool
    due_date: datetime | None
    completed_at: datetime | None
    reopened_count: int
    reassignment_count: int
    is_overdue: bool = False
    created_at: datetime
    updated_at: datetime


class DependencyCreate(BaseModel):
    blocking_task_id: str
    blocked_task_id: str


class DependencyResponse(BaseModel):
    id: str
    project_id: str
    blocking_task_id: str
    blocked_task_id: str
    created_at: datetime
    resolved_at: datetime | None


class RiskFactorResponse(BaseModel):
    feature_name: str
    feature_value: float
    contribution_score: float
    direction: str
    explanation: str


class PredictionResponse(BaseModel):
    id: str
    project_id: str
    delay_probability: float
    risk_score: int
    risk_level: str
    predicted_delay: bool
    model_version: str
    is_ml_model: bool
    data_freshness: str
    prediction_status: str
    risk_drivers: list[RiskFactorResponse]
    created_at: datetime


class RiskTrendPoint(BaseModel):
    prediction_id: str
    timestamp: datetime
    risk_score: int
    delay_probability: float
    risk_level: str


class AlertUpdateRequest(BaseModel):
    status: str | None = Field(default=None, pattern="^(OPEN|ACKNOWLEDGED|RESOLVED)$")
    assigned_user_id: str | None = None


class AlertResponse(BaseModel):
    id: str
    organization_id: str
    project_id: str
    project_name: str | None = None
    prediction_id: str | None
    alert_type: str
    rule_code: str
    severity: str
    title: str
    description: str
    status: str
    assigned_user_id: str | None
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    created_at: datetime


class RecommendationUpdateRequest(BaseModel):
    status: str = Field(pattern="^(OPEN|IN_PROGRESS|COMPLETED|DISMISSED)$")


class RecommendationResponse(BaseModel):
    id: str
    project_id: str
    prediction_id: str | None
    risk_factor: str
    explanation: str
    suggested_action: str
    priority: str
    status: str
    follow_up_date: datetime | None
    created_at: datetime


class WhatIfSimulateRequest(BaseModel):
    team_capacity_ratio_delta: float = Field(default=0.0, ge=-0.8, le=1.5)
    overdue_task_reduction_pct: float = Field(default=0.0, ge=0.0, le=1.0)
    blocked_task_reduction_pct: float = Field(default=0.0, ge=0.0, le=1.0)
    scope_change_reduction: int = Field(default=0, ge=0, le=50)
    sprint_completion_boost: float = Field(default=0.0, ge=-0.5, le=0.5)


class WhatIfSimulateResponse(BaseModel):
    project_id: str
    hypothetical_disclaimer: str
    original_risk_score: int
    simulated_risk_score: int
    risk_delta: int
    original_risk_level: str
    simulated_risk_level: str
    modified_assumptions: dict[str, Any]
    simulated_drivers: list[RiskFactorResponse]


class DashboardSummaryResponse(BaseModel):
    total_projects: int
    active_projects: int
    on_time_projects: int
    delayed_projects: int
    high_risk_projects: int
    critical_risk_projects: int
    average_risk_score: float
    overdue_tasks: int
    active_alerts: int
    risk_distribution: list[dict[str, Any]]
    health_trends: list[dict[str, Any]]
    recent_alerts: list[AlertResponse]
    upcoming_deadlines: list[ProjectResponse]
    portfolio: list[ProjectResponse]


class IntegrationConnectRequest(BaseModel):
    name: str = Field(default="Jira Cloud", min_length=2, max_length=120)
    base_url: str = Field(min_length=8, max_length=255)
    project_key: str = Field(default="", max_length=64)
    auth_mode: str = Field(default="oauth2", pattern="^(oauth2|api_token)$")


class IntegrationResponse(BaseModel):
    id: str
    organization_id: str
    provider: str
    name: str
    base_url: str
    project_key: str
    auth_mode: str
    status: str
    last_sync_at: datetime | None
    last_sync_status: str | None
    created_at: datetime


class NotificationPreferenceUpdate(BaseModel):
    in_app_enabled: bool | None = None
    email_enabled: bool | None = None
    min_severity: str | None = Field(default=None, pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    digest_frequency: str | None = Field(default=None, pattern="^(IMMEDIATE|DAILY|WEEKLY)$")


class NotificationPreferenceResponse(BaseModel):
    id: str
    organization_id: str
    user_id: str
    in_app_enabled: bool
    email_enabled: bool
    min_severity: str
    digest_frequency: str
    updated_at: datetime
