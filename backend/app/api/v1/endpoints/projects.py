"""Project portfolio, dashboard summary, tasks, dependencies, sprints, and resource APIs."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
import re

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, get_authorized_project, require_permission
from app.core.config import settings
from app.core.rbac import ORG_WIDE_PROJECT_ROLES
from app.core.security import ensure_utc, utc_now
from app.database.session import get_db
from app.models.project import (
    Project,
    Resource,
    Sprint,
    Task,
    TaskDependency,
    TaskStatusHistory,
)
from app.models.rbac import OrganizationMember, ProjectMembership, User
from app.models.risk import Alert, Prediction
from app.schemas.domain import (
    AlertResponse,
    DashboardSummaryResponse,
    DependencyCreate,
    DependencyResponse,
    PaginatedProjectsResponse,
    ProjectCreate,
    ProjectMemberAssignRequest,
    ProjectMemberResponse,
    ProjectResponse,
    ProjectUpdate,
    ResourceCreate,
    ResourceResponse,
    ResourceUpdate,
    SprintCreate,
    SprintResponse,
    SprintUpdate,
    TaskCreate,
    TaskResponse,
    TaskUpdate,
)
from app.services.rbac_service import list_visible_projects, record_audit_log
from app.services.risk_baseline_service import run_project_risk_assessment

router = APIRouter(prefix="/organizations/{organization_id}", tags=["projects_and_execution"])


def _get_visible_projects(db: Session, ctx: OrgContext) -> list[Project]:
    return list_visible_projects(
        db,
        user=ctx.user,
        role_name=ctx.role_name,
        organization_id=ctx.organization.id,
    )


def _build_project_telemetry_maps(
    db: Session, project_ids: list[str]
) -> tuple[dict[str, Prediction], dict[str, int], dict[str, int]]:
    """Batch-load latest prediction and open/overdue task counts per project."""
    if not project_ids:
        return {}, {}, {}

    now = utc_now()
    preds = db.scalars(
        select(Prediction)
        .where(Prediction.project_id.in_(project_ids))
        .order_by(Prediction.created_at.desc())
    ).all()
    latest_pred: dict[str, Prediction] = {}
    for pred in preds:
        if pred.project_id not in latest_pred:
            latest_pred[pred.project_id] = pred

    tasks = db.scalars(select(Task).where(Task.project_id.in_(project_ids))).all()
    open_counts: dict[str, int] = defaultdict(int)
    overdue_counts: dict[str, int] = defaultdict(int)
    for task in tasks:
        if task.status != "DONE":
            open_counts[task.project_id] += 1
            if task.due_date is not None and (ensure_utc(task.due_date) or now) < now:
                overdue_counts[task.project_id] += 1

    return latest_pred, open_counts, overdue_counts


def _serialize_project(
    project: Project,
    latest_pred: Prediction | None = None,
    open_tasks_count: int = 0,
    overdue_tasks_count: int = 0,
) -> ProjectResponse:
    return ProjectResponse(
        id=project.id,
        organization_id=project.organization_id,
        owner_user_id=project.owner_user_id,
        code=project.code,
        name=project.name,
        description=project.description,
        project_type=project.project_type,
        methodology=project.methodology,
        status=project.status,
        planned_start_date=project.planned_start_date,
        planned_end_date=project.planned_end_date,
        actual_end_date=project.actual_end_date,
        planned_progress=project.planned_progress,
        actual_progress=project.actual_progress,
        planned_budget=project.planned_budget,
        actual_cost_to_date=project.actual_cost_to_date,
        previous_release_slip_rate=project.previous_release_slip_rate,
        latest_risk_score=latest_pred.risk_score if latest_pred else None,
        latest_risk_level=latest_pred.risk_level if latest_pred else None,
        open_tasks_count=open_tasks_count,
        overdue_tasks_count=overdue_tasks_count,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def _serialize_task(task: Task, user_names: dict[str, str]) -> TaskResponse:
    now = utc_now()
    due_utc = ensure_utc(task.due_date)
    is_overdue = bool(task.status != "DONE" and due_utc is not None and due_utc < now)
    return TaskResponse(
        id=task.id,
        organization_id=task.organization_id,
        project_id=task.project_id,
        sprint_id=task.sprint_id,
        assignee_user_id=task.assignee_user_id,
        assignee_name=user_names.get(task.assignee_user_id or ""),
        title=task.title,
        description=task.description,
        task_type=task.task_type,
        priority=task.priority,
        status=task.status,
        story_points=task.story_points,
        is_scope_change=task.is_scope_change,
        due_date=task.due_date,
        completed_at=task.completed_at,
        reopened_count=task.reopened_count,
        reassignment_count=task.reassignment_count,
        is_overdue=is_overdue,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


def _serialize_sprint(sprint: Sprint) -> SprintResponse:
    return SprintResponse(
        id=sprint.id,
        organization_id=sprint.organization_id,
        project_id=sprint.project_id,
        name=sprint.name,
        sprint_number=sprint.sprint_number,
        start_date=sprint.start_date,
        end_date=sprint.end_date,
        planned_points=sprint.planned_points,
        completed_points=sprint.completed_points,
        status=sprint.status,
        created_at=sprint.created_at,
    )


def _serialize_resource(res: Resource) -> ResourceResponse:
    util = round((res.allocated_hours / res.weekly_capacity_hours) * 100.0, 1) if res.weekly_capacity_hours > 0 else 0.0
    return ResourceResponse(
        id=res.id,
        organization_id=res.organization_id,
        project_id=res.project_id,
        user_id=res.user_id,
        member_name=res.member_name,
        role_title=res.role_title,
        weekly_capacity_hours=res.weekly_capacity_hours,
        allocated_hours=res.allocated_hours,
        utilization_pct=util,
        created_at=res.created_at,
    )


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    ctx: OrgContext = Depends(require_permission("projects:read")),
    db: Session = Depends(get_db),
) -> DashboardSummaryResponse:
    """Return organization-scoped executive portfolio metrics from live MySQL records."""
    visible = _get_visible_projects(db, ctx)
    project_ids = [p.id for p in visible]
    latest_pred, open_counts, overdue_counts = _build_project_telemetry_maps(db, project_ids)
    now = utc_now()

    serialized = [
        _serialize_project(
            p,
            latest_pred=latest_pred.get(p.id),
            open_tasks_count=open_counts[p.id],
            overdue_tasks_count=overdue_counts[p.id],
        )
        for p in visible
    ]

    risk_buckets = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
    scores: list[int] = []
    on_time = 0
    delayed = 0
    active_count = 0

    for item, proj in zip(serialized, visible):
        if proj.status != "COMPLETED":
            active_count += 1
        score = item.latest_risk_score or 0
        level = item.latest_risk_level or "LOW"
        if item.latest_risk_score is not None:
            scores.append(score)
        risk_buckets[level] = risk_buckets.get(level, 0) + 1

        end_dt = ensure_utc(proj.planned_end_date) or now
        actual_dt = ensure_utc(proj.actual_end_date)
        is_delayed = (
            proj.status == "DELAYED"
            or (actual_dt is not None and actual_dt > end_dt)
            or (proj.status != "COMPLETED" and (end_dt < now or score >= settings.RISK_THRESHOLD_HIGH))
        )
        if is_delayed:
            delayed += 1
        else:
            on_time += 1

    avg_risk = round(sum(scores) / len(scores), 1) if scores else 0.0
    total_overdue = sum(overdue_counts.values())

    recent_alert_rows: list[Alert] = []
    if project_ids and "alerts:read" in ctx.permissions:
        recent_alert_rows = list(
            db.scalars(
                select(Alert)
                .where(
                    Alert.organization_id == ctx.organization.id,
                    Alert.project_id.in_(project_ids),
                    Alert.status.in_(["OPEN", "ACKNOWLEDGED"]),
                )
                .order_by(Alert.created_at.desc())
                .limit(10)
            ).all()
        )
    proj_name_map = {p.id: p.name for p in visible}
    recent_alerts = [
        AlertResponse(
            id=a.id,
            organization_id=a.organization_id,
            project_id=a.project_id,
            project_name=proj_name_map.get(a.project_id),
            prediction_id=a.prediction_id,
            alert_type=a.alert_type,
            rule_code=a.rule_code,
            severity=a.severity,
            title=a.title,
            description=a.description,
            status=a.status,
            assigned_user_id=a.assigned_user_id,
            acknowledged_at=a.acknowledged_at,
            resolved_at=a.resolved_at,
            created_at=a.created_at,
        )
        for a in recent_alert_rows
    ]

    # Build health trend directly from stored Predictions grouped by day
    health_trends: list[dict[str, object]] = []
    if project_ids:
        hist_preds = db.scalars(
            select(Prediction)
            .where(Prediction.project_id.in_(project_ids))
            .order_by(Prediction.created_at.asc())
            .limit(200)
        ).all()
        by_day: dict[str, list[int]] = defaultdict(list)
        for pred in hist_preds:
            dt = ensure_utc(pred.created_at) or now
            day_key = dt.strftime("%Y-%m-%d")
            by_day[day_key].append(pred.risk_score)
        for day_key in sorted(by_day.keys())[-14:]:
            day_scores = by_day[day_key]
            health_trends.append(
                {
                    "date": day_key,
                    "avg_risk_score": round(sum(day_scores) / len(day_scores), 1),
                    "assessments": len(day_scores),
                }
            )

    upcoming = sorted(
        [item for item in serialized if item.status != "COMPLETED"],
        key=lambda x: ensure_utc(x.planned_end_date) or now,
    )[:6]

    return DashboardSummaryResponse(
        total_projects=len(serialized),
        active_projects=active_count,
        on_time_projects=on_time,
        delayed_projects=delayed,
        high_risk_projects=risk_buckets.get("HIGH", 0),
        critical_risk_projects=risk_buckets.get("CRITICAL", 0),
        average_risk_score=avg_risk,
        overdue_tasks=total_overdue,
        active_alerts=len(recent_alerts),
        risk_distribution=[{"level": k, "count": v} for k, v in risk_buckets.items()],
        health_trends=health_trends,
        recent_alerts=recent_alerts,
        upcoming_deadlines=upcoming,
        portfolio=serialized[:20],
    )


@router.get("/projects", response_model=PaginatedProjectsResponse)
def list_projects(
    q: str = Query(default="", max_length=120),
    status_filter: str = Query(default="", alias="status"),
    risk_level: str = Query(default=""),
    methodology: str = Query(default=""),
    sort_by: str = Query(default="created_at", pattern="^(created_at|planned_end_date|name|risk_score)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: OrgContext = Depends(require_permission("projects:read")),
    db: Session = Depends(get_db),
) -> PaginatedProjectsResponse:
    """Search, filter, sort, and paginate visible organization projects."""
    visible = _get_visible_projects(db, ctx)
    latest_pred, open_counts, overdue_counts = _build_project_telemetry_maps(
        db, [p.id for p in visible]
    )
    items = [
        _serialize_project(
            p,
            latest_pred=latest_pred.get(p.id),
            open_tasks_count=open_counts[p.id],
            overdue_tasks_count=overdue_counts[p.id],
        )
        for p in visible
    ]

    q_norm = q.strip().lower()
    if q_norm:
        items = [
            i
            for i in items
            if q_norm in i.name.lower() or q_norm in i.code.lower() or q_norm in i.description.lower()
        ]
    if status_filter:
        items = [i for i in items if i.status.upper() == status_filter.upper()]
    if risk_level:
        items = [i for i in items if (i.latest_risk_level or "").upper() == risk_level.upper()]
    if methodology:
        items = [i for i in items if i.methodology.lower() == methodology.lower()]

    reverse = sort_order == "desc"
    if sort_by == "name":
        items.sort(key=lambda i: i.name.lower(), reverse=reverse)
    elif sort_by == "planned_end_date":
        items.sort(key=lambda i: ensure_utc(i.planned_end_date) or utc_now(), reverse=reverse)
    elif sort_by == "risk_score":
        items.sort(key=lambda i: i.latest_risk_score or 0, reverse=reverse)
    else:
        items.sort(key=lambda i: ensure_utc(i.created_at) or utc_now(), reverse=reverse)

    total = len(items)
    start = (page - 1) * page_size
    return PaginatedProjectsResponse(
        items=items[start : start + page_size],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/projects", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    ctx: OrgContext = Depends(require_permission("projects:create")),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    """Create a project inside the active organization and run an initial baseline assessment."""
    normalized_code = re.sub(r"[^A-Z0-9_-]", "", payload.code.strip().upper())
    if len(normalized_code) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Project code must contain at least 2 alphanumeric characters.",
        )

    dup = db.scalar(
        select(Project).where(
            Project.organization_id == ctx.organization.id,
            Project.code == normalized_code,
        )
    )
    if dup is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Project code '{normalized_code}' already exists in this organization.",
        )

    if ensure_utc(payload.planned_end_date) < ensure_utc(payload.planned_start_date):  # type: ignore[operator]
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Planned end date must be on or after planned start date.",
        )

    project = Project(
        organization_id=ctx.organization.id,
        owner_user_id=ctx.user.id,
        code=normalized_code,
        name=payload.name.strip(),
        description=payload.description.strip(),
        project_type=payload.project_type.strip(),
        methodology=payload.methodology.strip(),
        status="IN_PROGRESS",
        planned_start_date=payload.planned_start_date,
        planned_end_date=payload.planned_end_date,
        planned_budget=payload.planned_budget,
        planned_progress=payload.planned_progress,
        actual_progress=payload.actual_progress,
        previous_release_slip_rate=payload.previous_release_slip_rate,
        data_origin="production",
    )
    db.add(project)
    db.flush()

    db.add(
        ProjectMembership(
            organization_id=ctx.organization.id,
            project_id=project.id,
            user_id=ctx.user.id,
            project_role=ctx.role_name,
        )
    )
    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="project.created",
        resource_type="project",
        resource_id=project.id,
        details={"code": project.code, "name": project.name},
        ip_address=ctx.client_ip,
    )
    db.commit()
    db.refresh(project)

    prediction = run_project_risk_assessment(db, project)
    return _serialize_project(project, latest_pred=prediction)


@router.get("/projects/{project_id}", response_model=ProjectResponse)
def get_project_detail(
    project_id: str,
    ctx: OrgContext = Depends(require_permission("projects:read")),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    """Fetch full details for a single authorized project."""
    project = get_authorized_project(db, ctx, project_id)
    latest_pred, open_counts, overdue_counts = _build_project_telemetry_maps(db, [project.id])
    return _serialize_project(
        project,
        latest_pred=latest_pred.get(project.id),
        open_tasks_count=open_counts[project.id],
        overdue_tasks_count=overdue_counts[project.id],
    )


@router.patch("/projects/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    ctx: OrgContext = Depends(require_permission("projects:update")),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    """Update project fields inside the organization and audit changes."""
    project = get_authorized_project(db, ctx, project_id)
    changes = payload.model_dump(exclude_unset=True)
    if (
        "planned_end_date" in changes
        and changes["planned_end_date"] is not None
        and ensure_utc(changes["planned_end_date"]) < ensure_utc(project.planned_start_date)  # type: ignore[operator]
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Planned end date cannot precede planned start date.",
        )

    for key, value in changes.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(project, key, value)

    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="project.updated",
        resource_type="project",
        resource_id=project.id,
        details={"updated_fields": sorted(changes.keys())},
        ip_address=ctx.client_ip,
    )
    db.commit()
    db.refresh(project)

    latest_pred, open_counts, overdue_counts = _build_project_telemetry_maps(db, [project.id])
    return _serialize_project(
        project,
        latest_pred=latest_pred.get(project.id),
        open_tasks_count=open_counts[project.id],
        overdue_tasks_count=overdue_counts[project.id],
    )


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: str,
    ctx: OrgContext = Depends(require_permission("projects:delete")),
    db: Session = Depends(get_db),
) -> None:
    """Delete a project (restricted to owners/admins with projects:delete)."""
    project = get_authorized_project(db, ctx, project_id)
    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="project.deleted",
        resource_type="project",
        resource_id=project.id,
        details={"code": project.code, "name": project.name},
        ip_address=ctx.client_ip,
    )
    db.delete(project)
    db.commit()


# ---------------------------------------------------------------------------
# Project team memberships
# ---------------------------------------------------------------------------


@router.get("/projects/{project_id}/members", response_model=list[ProjectMemberResponse])
def list_project_members(
    project_id: str,
    ctx: OrgContext = Depends(require_permission("projects:read")),
    db: Session = Depends(get_db),
) -> list[ProjectMemberResponse]:
    """List users explicitly assigned to a project."""
    project = get_authorized_project(db, ctx, project_id)
    memberships = db.scalars(
        select(ProjectMembership)
        .where(ProjectMembership.project_id == project.id)
        .order_by(ProjectMembership.created_at.asc())
    ).all()
    user_ids = [m.user_id for m in memberships]
    users_map = (
        {u.id: u for u in db.scalars(select(User).where(User.id.in_(user_ids))).all()}
        if user_ids
        else {}
    )
    results: list[ProjectMemberResponse] = []
    for m in memberships:
        user = users_map.get(m.user_id)
        if user is None:
            continue
        results.append(
            ProjectMemberResponse(
                id=m.id,
                project_id=m.project_id,
                user_id=m.user_id,
                email=user.email,
                full_name=user.full_name,
                project_role=m.project_role,
                created_at=m.created_at,
            )
        )
    return results


@router.post("/projects/{project_id}/members", response_model=ProjectMemberResponse, status_code=status.HTTP_201_CREATED)
def assign_project_member(
    project_id: str,
    payload: ProjectMemberAssignRequest,
    ctx: OrgContext = Depends(require_permission("projects:update")),
    db: Session = Depends(get_db),
) -> ProjectMemberResponse:
    """Assign an existing active organization member to a project."""
    project = get_authorized_project(db, ctx, project_id)
    org_member = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == ctx.organization.id,
            OrganizationMember.user_id == payload.user_id,
            OrganizationMember.status == "active",
        )
    )
    if org_member is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active organization member not found for this user_id.",
        )

    user = db.get(User, payload.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    existing = db.scalar(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project.id,
            ProjectMembership.user_id == payload.user_id,
        )
    )
    if existing is None:
        existing = ProjectMembership(
            organization_id=ctx.organization.id,
            project_id=project.id,
            user_id=payload.user_id,
            project_role=payload.project_role.strip(),
        )
        db.add(existing)
        db.flush()
    else:
        existing.project_role = payload.project_role.strip()

    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="project.member_assigned",
        resource_type="project_membership",
        resource_id=existing.id,
        details={
            "project_id": project.id,
            "user_id": payload.user_id,
            "project_role": existing.project_role,
        },
        ip_address=ctx.client_ip,
    )
    db.commit()
    db.refresh(existing)
    return ProjectMemberResponse(
        id=existing.id,
        project_id=existing.project_id,
        user_id=existing.user_id,
        email=user.email,
        full_name=user.full_name,
        project_role=existing.project_role,
        created_at=existing.created_at,
    )


@router.delete("/projects/{project_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_project_member(
    project_id: str,
    user_id: str,
    ctx: OrgContext = Depends(require_permission("projects:update")),
    db: Session = Depends(get_db),
) -> None:
    """Remove a user from a project team."""
    project = get_authorized_project(db, ctx, project_id)
    existing = db.scalar(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project.id,
            ProjectMembership.user_id == user_id,
        )
    )
    if existing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project member not found.")
    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="project.member_removed",
        resource_type="project_membership",
        resource_id=existing.id,
        details={"project_id": project.id, "user_id": user_id},
        ip_address=ctx.client_ip,
    )
    db.delete(existing)
    db.commit()


# ---------------------------------------------------------------------------
# Sprints
# ---------------------------------------------------------------------------


@router.get("/sprints", response_model=list[SprintResponse])
def list_org_sprints(
    ctx: OrgContext = Depends(require_permission("projects:read")),
    db: Session = Depends(get_db),
) -> list[SprintResponse]:
    """List sprints across all visible projects in the organization."""
    visible_ids = [p.id for p in _get_visible_projects(db, ctx)]
    if not visible_ids:
        return []
    sprints = db.scalars(
        select(Sprint)
        .where(Sprint.project_id.in_(visible_ids))
        .order_by(Sprint.start_date.desc())
    ).all()
    return [_serialize_sprint(s) for s in sprints]


@router.get("/projects/{project_id}/sprints", response_model=list[SprintResponse])
def list_project_sprints(
    project_id: str,
    ctx: OrgContext = Depends(require_permission("projects:read")),
    db: Session = Depends(get_db),
) -> list[SprintResponse]:
    """List sprints belonging to one project."""
    project = get_authorized_project(db, ctx, project_id)
    sprints = db.scalars(
        select(Sprint)
        .where(Sprint.project_id == project.id)
        .order_by(Sprint.sprint_number.asc())
    ).all()
    return [_serialize_sprint(s) for s in sprints]


@router.post("/projects/{project_id}/sprints", response_model=SprintResponse, status_code=status.HTTP_201_CREATED)
def create_sprint(
    project_id: str,
    payload: SprintCreate,
    ctx: OrgContext = Depends(require_permission("projects:update")),
    db: Session = Depends(get_db),
) -> SprintResponse:
    """Create a sprint in an authorized project."""
    project = get_authorized_project(db, ctx, project_id)
    if ensure_utc(payload.end_date) < ensure_utc(payload.start_date):  # type: ignore[operator]
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Sprint end date must be on or after start date.",
        )
    sprint = Sprint(
        organization_id=ctx.organization.id,
        project_id=project.id,
        name=payload.name.strip(),
        sprint_number=payload.sprint_number,
        start_date=payload.start_date,
        end_date=payload.end_date,
        planned_points=payload.planned_points,
        completed_points=payload.completed_points,
        status=payload.status.strip().upper(),
    )
    db.add(sprint)
    db.flush()
    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="sprint.created",
        resource_type="sprint",
        resource_id=sprint.id,
        details={"project_id": project.id, "name": sprint.name},
        ip_address=ctx.client_ip,
    )
    db.commit()
    db.refresh(sprint)
    return _serialize_sprint(sprint)


@router.patch("/projects/{project_id}/sprints/{sprint_id}", response_model=SprintResponse)
def update_sprint(
    project_id: str,
    sprint_id: str,
    payload: SprintUpdate,
    ctx: OrgContext = Depends(require_permission("projects:update")),
    db: Session = Depends(get_db),
) -> SprintResponse:
    """Update sprint metrics or status."""
    project = get_authorized_project(db, ctx, project_id)
    sprint = db.get(Sprint, sprint_id)
    if sprint is None or sprint.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sprint not found.")
    for key, value in payload.model_dump(exclude_unset=True).items():
        if key == "status" and isinstance(value, str):
            value = value.strip().upper()
        elif isinstance(value, str):
            value = value.strip()
        setattr(sprint, key, value)
    db.commit()
    db.refresh(sprint)
    return _serialize_sprint(sprint)


# ---------------------------------------------------------------------------
# Resources & Capacity
# ---------------------------------------------------------------------------


@router.get("/resources", response_model=list[ResourceResponse])
def list_org_resources(
    ctx: OrgContext = Depends(require_permission("projects:read")),
    db: Session = Depends(get_db),
) -> list[ResourceResponse]:
    """List resource allocations across visible organization projects."""
    visible_ids = [p.id for p in _get_visible_projects(db, ctx)]
    if not visible_ids:
        return []
    rows = db.scalars(
        select(Resource)
        .where(Resource.project_id.in_(visible_ids))
        .order_by(Resource.created_at.desc())
    ).all()
    return [_serialize_resource(r) for r in rows]


@router.get("/projects/{project_id}/resources", response_model=list[ResourceResponse])
def list_project_resources(
    project_id: str,
    ctx: OrgContext = Depends(require_permission("projects:read")),
    db: Session = Depends(get_db),
) -> list[ResourceResponse]:
    """List resource allocations assigned to a project."""
    project = get_authorized_project(db, ctx, project_id)
    rows = db.scalars(
        select(Resource)
        .where(Resource.project_id == project.id)
        .order_by(Resource.created_at.desc())
    ).all()
    return [_serialize_resource(r) for r in rows]


@router.post("/projects/{project_id}/resources", response_model=ResourceResponse, status_code=status.HTTP_201_CREATED)
def create_resource(
    project_id: str,
    payload: ResourceCreate,
    ctx: OrgContext = Depends(require_permission("projects:update")),
    db: Session = Depends(get_db),
) -> ResourceResponse:
    """Create a project resource allocation record."""
    project = get_authorized_project(db, ctx, project_id)
    if payload.user_id:
        in_org = db.scalar(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == ctx.organization.id,
                OrganizationMember.user_id == payload.user_id,
            )
        )
        if in_org is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Referenced user is not a member of this organization.",
            )
    resource = Resource(
        organization_id=ctx.organization.id,
        project_id=project.id,
        user_id=payload.user_id,
        member_name=payload.member_name.strip(),
        role_title=payload.role_title.strip(),
        weekly_capacity_hours=payload.weekly_capacity_hours,
        allocated_hours=payload.allocated_hours,
    )
    db.add(resource)
    db.flush()
    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="resource.created",
        resource_type="resource",
        resource_id=resource.id,
        details={"project_id": project.id, "member_name": resource.member_name},
        ip_address=ctx.client_ip,
    )
    db.commit()
    db.refresh(resource)
    return _serialize_resource(resource)


@router.patch("/projects/{project_id}/resources/{resource_id}", response_model=ResourceResponse)
def update_resource(
    project_id: str,
    resource_id: str,
    payload: ResourceUpdate,
    ctx: OrgContext = Depends(require_permission("projects:update")),
    db: Session = Depends(get_db),
) -> ResourceResponse:
    """Update capacity or allocation hours for a resource."""
    project = get_authorized_project(db, ctx, project_id)
    resource = db.get(Resource, resource_id)
    if resource is None or resource.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found.")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(resource, key, value.strip() if isinstance(value, str) else value)
    db.commit()
    db.refresh(resource)
    return _serialize_resource(resource)


# ---------------------------------------------------------------------------
# Tasks & Dependencies
# ---------------------------------------------------------------------------


def _load_user_names(db: Session, user_ids: list[str]) -> dict[str, str]:
    clean_ids = [uid for uid in set(user_ids) if uid]
    if not clean_ids:
        return {}
    return {
        u.id: u.full_name
        for u in db.scalars(select(User).where(User.id.in_(clean_ids))).all()
    }


@router.get("/tasks", response_model=list[TaskResponse])
def list_org_tasks(
    project_id: str = Query(default=""),
    status_filter: str = Query(default="", alias="status"),
    priority: str = Query(default=""),
    q: str = Query(default=""),
    ctx: OrgContext = Depends(require_permission("tasks:read")),
    db: Session = Depends(get_db),
) -> list[TaskResponse]:
    """List tasks across visible projects in the organization."""
    visible_ids = [p.id for p in _get_visible_projects(db, ctx)]
    if not visible_ids:
        return []
    if project_id:
        if project_id not in visible_ids:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Project access denied.")
        target_ids = [project_id]
    else:
        target_ids = visible_ids

    tasks = list(
        db.scalars(
            select(Task)
            .where(Task.project_id.in_(target_ids))
            .order_by(Task.created_at.desc())
        ).all()
    )
    if status_filter:
        tasks = [t for t in tasks if t.status.upper() == status_filter.upper()]
    if priority:
        tasks = [t for t in tasks if t.priority.upper() == priority.upper()]
    if q.strip():
        qn = q.strip().lower()
        tasks = [t for t in tasks if qn in t.title.lower() or qn in t.description.lower()]

    names = _load_user_names(db, [t.assignee_user_id or "" for t in tasks])
    return [_serialize_task(t, names) for t in tasks]


@router.get("/projects/{project_id}/tasks", response_model=list[TaskResponse])
def list_project_tasks(
    project_id: str,
    ctx: OrgContext = Depends(require_permission("tasks:read")),
    db: Session = Depends(get_db),
) -> list[TaskResponse]:
    """List all tasks for an authorized project."""
    project = get_authorized_project(db, ctx, project_id)
    tasks = list(
        db.scalars(
            select(Task).where(Task.project_id == project.id).order_by(Task.created_at.desc())
        ).all()
    )
    names = _load_user_names(db, [t.assignee_user_id or "" for t in tasks])
    return [_serialize_task(t, names) for t in tasks]


@router.post("/projects/{project_id}/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    project_id: str,
    payload: TaskCreate,
    ctx: OrgContext = Depends(require_permission("tasks:create")),
    db: Session = Depends(get_db),
) -> TaskResponse:
    """Create a task in an authorized project."""
    project = get_authorized_project(db, ctx, project_id)
    if payload.assignee_user_id and payload.assignee_user_id != ctx.user.id:
        if "tasks:assign" not in ctx.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Missing required permission: tasks:assign",
            )
    if payload.sprint_id:
        sprint = db.get(Sprint, payload.sprint_id)
        if sprint is None or sprint.project_id != project.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sprint not found in project.")

    norm_status = payload.status.strip().upper()
    task = Task(
        organization_id=ctx.organization.id,
        project_id=project.id,
        sprint_id=payload.sprint_id,
        assignee_user_id=payload.assignee_user_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        task_type=payload.task_type.strip().lower(),
        priority=payload.priority.strip().upper(),
        status=norm_status,
        story_points=payload.story_points,
        is_scope_change=payload.is_scope_change,
        due_date=payload.due_date,
        completed_at=utc_now() if norm_status == "DONE" else None,
    )
    db.add(task)
    db.flush()

    db.add(
        TaskStatusHistory(
            organization_id=ctx.organization.id,
            project_id=project.id,
            task_id=task.id,
            changed_by_user_id=ctx.user.id,
            from_status=None,
            to_status=norm_status,
        )
    )
    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="task.created",
        resource_type="task",
        resource_id=task.id,
        details={"project_id": project.id, "title": task.title, "status": norm_status},
        ip_address=ctx.client_ip,
    )
    db.commit()
    db.refresh(task)
    names = _load_user_names(db, [task.assignee_user_id or ""])
    return _serialize_task(task, names)


@router.patch("/projects/{project_id}/tasks/{task_id}", response_model=TaskResponse)
def update_task(
    project_id: str,
    task_id: str,
    payload: TaskUpdate,
    ctx: OrgContext = Depends(require_permission("tasks:update")),
    db: Session = Depends(get_db),
) -> TaskResponse:
    """Update task attributes, enforcing tasks:assign when reassigning to another user."""
    project = get_authorized_project(db, ctx, project_id)
    task = db.get(Task, task_id)
    if task is None or task.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")

    changes = payload.model_dump(exclude_unset=True)
    if "assignee_user_id" in changes and changes["assignee_user_id"] != task.assignee_user_id:
        new_assignee = changes["assignee_user_id"]
        if new_assignee is not None and new_assignee != ctx.user.id and "tasks:assign" not in ctx.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Missing required permission: tasks:assign",
            )
        task.reassignment_count += 1

    old_status = task.status
    if "status" in changes and changes["status"] is not None:
        changes["status"] = str(changes["status"]).strip().upper()
    if "priority" in changes and changes["priority"] is not None:
        changes["priority"] = str(changes["priority"]).strip().upper()

    for key, value in changes.items():
        setattr(task, key, value.strip() if isinstance(value, str) else value)

    if task.status != old_status:
        if old_status == "DONE" and task.status != "DONE":
            task.reopened_count += 1
            task.completed_at = None
        elif task.status == "DONE":
            task.completed_at = utc_now()
        db.add(
            TaskStatusHistory(
                organization_id=ctx.organization.id,
                project_id=project.id,
                task_id=task.id,
                changed_by_user_id=ctx.user.id,
                from_status=old_status,
                to_status=task.status,
            )
        )

    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="task.updated",
        resource_type="task",
        resource_id=task.id,
        details={"updated_fields": sorted(changes.keys())},
        ip_address=ctx.client_ip,
    )
    db.commit()
    db.refresh(task)
    names = _load_user_names(db, [task.assignee_user_id or ""])
    return _serialize_task(task, names)


@router.delete("/projects/{project_id}/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    project_id: str,
    task_id: str,
    ctx: OrgContext = Depends(require_permission("tasks:delete")),
    db: Session = Depends(get_db),
) -> None:
    """Delete a task inside an authorized project."""
    project = get_authorized_project(db, ctx, project_id)
    task = db.get(Task, task_id)
    if task is None or task.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="task.deleted",
        resource_type="task",
        resource_id=task.id,
        details={"project_id": project.id, "title": task.title},
        ip_address=ctx.client_ip,
    )
    db.delete(task)
    db.commit()


@router.get("/projects/{project_id}/dependencies", response_model=list[DependencyResponse])
def list_dependencies(
    project_id: str,
    ctx: OrgContext = Depends(require_permission("tasks:read")),
    db: Session = Depends(get_db),
) -> list[DependencyResponse]:
    """List task dependency links for a project."""
    project = get_authorized_project(db, ctx, project_id)
    deps = db.scalars(
        select(TaskDependency)
        .where(TaskDependency.project_id == project.id)
        .order_by(TaskDependency.created_at.desc())
    ).all()
    return [
        DependencyResponse(
            id=d.id,
            project_id=d.project_id,
            blocking_task_id=d.blocking_task_id,
            blocked_task_id=d.blocked_task_id,
            created_at=d.created_at,
            resolved_at=d.resolved_at,
        )
        for d in deps
    ]


@router.post(
    "/projects/{project_id}/dependencies",
    response_model=DependencyResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_dependency(
    project_id: str,
    payload: DependencyCreate,
    ctx: OrgContext = Depends(require_permission("tasks:update")),
    db: Session = Depends(get_db),
) -> DependencyResponse:
    """Create a task blocking dependency inside a project."""
    project = get_authorized_project(db, ctx, project_id)
    if payload.blocking_task_id == payload.blocked_task_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A task cannot block itself.",
        )

    t1 = db.get(Task, payload.blocking_task_id)
    t2 = db.get(Task, payload.blocked_task_id)
    if (
        t1 is None
        or t2 is None
        or t1.project_id != project.id
        or t2.project_id != project.id
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Both tasks must belong to this project.",
        )

    dup = db.scalar(
        select(TaskDependency).where(
            TaskDependency.blocking_task_id == payload.blocking_task_id,
            TaskDependency.blocked_task_id == payload.blocked_task_id,
        )
    )
    if dup is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Dependency already exists.")

    dep = TaskDependency(
        organization_id=ctx.organization.id,
        project_id=project.id,
        blocking_task_id=payload.blocking_task_id,
        blocked_task_id=payload.blocked_task_id,
    )
    db.add(dep)
    db.commit()
    db.refresh(dep)
    return DependencyResponse(
        id=dep.id,
        project_id=dep.project_id,
        blocking_task_id=dep.blocking_task_id,
        blocked_task_id=dep.blocked_task_id,
        created_at=dep.created_at,
        resolved_at=dep.resolved_at,
    )


@router.delete("/projects/{project_id}/dependencies/{dependency_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dependency(
    project_id: str,
    dependency_id: str,
    ctx: OrgContext = Depends(require_permission("tasks:update")),
    db: Session = Depends(get_db),
) -> None:
    """Remove a dependency edge from a project."""
    project = get_authorized_project(db, ctx, project_id)
    dep = db.get(TaskDependency, dependency_id)
    if dep is None or dep.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dependency not found.")
    db.delete(dep)
    db.commit()
