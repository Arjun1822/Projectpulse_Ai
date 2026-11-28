"""Risk assessment, prediction history, alerts, recommendations, what-if, reports, integrations, and notifications."""

from __future__ import annotations

import csv
import io
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, get_authorized_project, require_permission
from app.core.security import utc_now
from app.database.session import get_db
from app.models.project import Project
from app.models.rbac import OrganizationMember
from app.models.risk import (
    Alert,
    Integration,
    NotificationPreference,
    Prediction,
    Recommendation,
    RiskFactor,
)
from app.schemas.domain import (
    AlertResponse,
    AlertUpdateRequest,
    IntegrationConnectRequest,
    IntegrationResponse,
    NotificationPreferenceResponse,
    NotificationPreferenceUpdate,
    PredictionResponse,
    RecommendationResponse,
    RecommendationUpdateRequest,
    RiskFactorResponse,
    RiskTrendPoint,
    WhatIfSimulateRequest,
    WhatIfSimulateResponse,
)
from app.services.rbac_service import list_visible_projects, record_audit_log
from app.services.risk_baseline_service import (
    compute_project_telemetry_features,
    run_project_risk_assessment,
    score_features_baseline,
)

router = APIRouter(prefix="/organizations/{organization_id}", tags=["risk_alerts_and_operations"])


def _visible_project_map(db: Session, ctx: OrgContext) -> dict[str, Project]:
    return {
        p.id: p
        for p in list_visible_projects(
            db,
            user=ctx.user,
            role_name=ctx.role_name,
            organization_id=ctx.organization.id,
        )
    }


def _serialize_prediction(db: Session, pred: Prediction) -> PredictionResponse:
    factors = db.scalars(
        select(RiskFactor)
        .where(RiskFactor.prediction_id == pred.id)
        .order_by(RiskFactor.created_at.asc())
    ).all()
    drivers = sorted(
        [
            RiskFactorResponse(
                feature_name=f.feature_name,
                feature_value=f.feature_value,
                contribution_score=f.contribution_score,
                direction=f.direction,
                explanation=f.explanation,
            )
            for f in factors
        ],
        key=lambda d: abs(d.contribution_score),
        reverse=True,
    )
    return PredictionResponse(
        id=pred.id,
        project_id=pred.project_id,
        delay_probability=pred.delay_probability,
        risk_score=pred.risk_score,
        risk_level=pred.risk_level,
        predicted_delay=pred.predicted_delay,
        model_version=pred.model_version,
        is_ml_model=pred.is_ml_model,
        data_freshness=pred.data_freshness,
        prediction_status=pred.prediction_status,
        risk_drivers=drivers,
        created_at=pred.created_at,
    )


def _serialize_alert(alert: Alert, project_name: str | None = None) -> AlertResponse:
    return AlertResponse(
        id=alert.id,
        organization_id=alert.organization_id,
        project_id=alert.project_id,
        project_name=project_name,
        prediction_id=alert.prediction_id,
        alert_type=alert.alert_type,
        rule_code=alert.rule_code,
        severity=alert.severity,
        title=alert.title,
        description=alert.description,
        status=alert.status,
        assigned_user_id=alert.assigned_user_id,
        acknowledged_at=alert.acknowledged_at,
        resolved_at=alert.resolved_at,
        created_at=alert.created_at,
    )


def _serialize_rec(rec: Recommendation) -> RecommendationResponse:
    return RecommendationResponse(
        id=rec.id,
        project_id=rec.project_id,
        prediction_id=rec.prediction_id,
        risk_factor=rec.risk_factor,
        explanation=rec.explanation,
        suggested_action=rec.suggested_action,
        priority=rec.priority,
        status=rec.status,
        follow_up_date=rec.follow_up_date,
        created_at=rec.created_at,
    )


# ---------------------------------------------------------------------------
# Baseline Risk Predictions & Trend
# ---------------------------------------------------------------------------


@router.post("/projects/{project_id}/predict", response_model=PredictionResponse)
def run_prediction(
    project_id: str,
    ctx: OrgContext = Depends(require_permission("risks:predict")),
    db: Session = Depends(get_db),
) -> PredictionResponse:
    """Compute a reproducible baseline heuristic risk prediction from live project telemetry."""
    project = get_authorized_project(db, ctx, project_id)
    pred = run_project_risk_assessment(db, project)
    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="risk.prediction_run",
        resource_type="prediction",
        resource_id=pred.id,
        details={
            "project_id": project.id,
            "risk_score": pred.risk_score,
            "risk_level": pred.risk_level,
            "model_version": pred.model_version,
        },
        ip_address=ctx.client_ip,
    )
    db.commit()
    return _serialize_prediction(db, pred)


@router.get("/projects/{project_id}/predictions", response_model=list[PredictionResponse])
def list_project_predictions(
    project_id: str,
    limit: int = Query(default=25, ge=1, le=100),
    ctx: OrgContext = Depends(require_permission("risks:read")),
    db: Session = Depends(get_db),
) -> list[PredictionResponse]:
    """Return historical baseline predictions for one authorized project."""
    project = get_authorized_project(db, ctx, project_id)
    preds = db.scalars(
        select(Prediction)
        .where(Prediction.project_id == project.id)
        .order_by(Prediction.created_at.desc())
        .limit(limit)
    ).all()
    return [_serialize_prediction(db, p) for p in preds]


@router.get("/predictions", response_model=list[PredictionResponse])
def list_org_predictions(
    limit: int = Query(default=50, ge=1, le=200),
    ctx: OrgContext = Depends(require_permission("risks:read")),
    db: Session = Depends(get_db),
) -> list[PredictionResponse]:
    """List recent risk predictions across all visible projects in the organization."""
    visible = _visible_project_map(db, ctx)
    if not visible:
        return []
    preds = db.scalars(
        select(Prediction)
        .where(Prediction.project_id.in_(list(visible.keys())))
        .order_by(Prediction.created_at.desc())
        .limit(limit)
    ).all()
    return [_serialize_prediction(db, p) for p in preds]


@router.get("/projects/{project_id}/risk-trend", response_model=list[RiskTrendPoint])
def get_project_risk_trend(
    project_id: str,
    ctx: OrgContext = Depends(require_permission("risks:read")),
    db: Session = Depends(get_db),
) -> list[RiskTrendPoint]:
    """Return chronological risk trend points from stored Predictions."""
    project = get_authorized_project(db, ctx, project_id)
    preds = db.scalars(
        select(Prediction)
        .where(Prediction.project_id == project.id)
        .order_by(Prediction.created_at.asc())
        .limit(100)
    ).all()
    return [
        RiskTrendPoint(
            prediction_id=p.id,
            timestamp=p.created_at,
            risk_score=p.risk_score,
            delay_probability=p.delay_probability,
            risk_level=p.risk_level,
        )
        for p in preds
    ]


# ---------------------------------------------------------------------------
# What-If Simulation
# ---------------------------------------------------------------------------


@router.post("/projects/{project_id}/simulate", response_model=WhatIfSimulateResponse)
def simulate_what_if(
    project_id: str,
    payload: WhatIfSimulateRequest,
    ctx: OrgContext = Depends(require_permission("risks:predict")),
    db: Session = Depends(get_db),
) -> WhatIfSimulateResponse:
    """Compute a non-persisted hypothetical risk simulation strictly tagged as exploratory."""
    project = get_authorized_project(db, ctx, project_id)
    base_features = compute_project_telemetry_features(db, project)
    _, orig_score, orig_level, _ = score_features_baseline(base_features)

    sim_features = dict(base_features)
    sim_features["team_capacity_ratio"] = max(
        0.2, min(2.5, base_features["team_capacity_ratio"] + payload.team_capacity_ratio_delta)
    )
    sim_features["overdue_task_ratio"] = max(
        0.0, base_features["overdue_task_ratio"] * (1.0 - payload.overdue_task_reduction_pct)
    )
    sim_features["blocked_task_ratio"] = max(
        0.0, base_features["blocked_task_ratio"] * (1.0 - payload.blocked_task_reduction_pct)
    )
    sim_features["scope_change_count"] = max(
        0.0, base_features["scope_change_count"] - float(payload.scope_change_reduction)
    )
    sim_features["sprint_completion_rate"] = max(
        0.0, min(1.0, base_features["sprint_completion_rate"] + payload.sprint_completion_boost)
    )

    _, sim_score, sim_level, sim_drivers = score_features_baseline(sim_features)
    return WhatIfSimulateResponse(
        project_id=project.id,
        hypothetical_disclaimer=(
            "Hypothetical scenario using the baseline heuristic scorer — not persisted and not an ML forecast."
        ),
        original_risk_score=orig_score,
        simulated_risk_score=sim_score,
        risk_delta=sim_score - orig_score,
        original_risk_level=orig_level,
        simulated_risk_level=sim_level,
        modified_assumptions=payload.model_dump(),
        simulated_drivers=[RiskFactorResponse(**d) for d in sim_drivers],
    )


# ---------------------------------------------------------------------------
# Alerts & Early Warnings
# ---------------------------------------------------------------------------


@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts(
    status_filter: str = Query(default="", alias="status"),
    severity: str = Query(default=""),
    project_id: str = Query(default=""),
    ctx: OrgContext = Depends(require_permission("alerts:read")),
    db: Session = Depends(get_db),
) -> list[AlertResponse]:
    """List alerts across visible projects inside the organization."""
    visible = _visible_project_map(db, ctx)
    if not visible:
        return []
    if project_id:
        if project_id not in visible:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Project access denied.")
        target_ids = [project_id]
    else:
        target_ids = list(visible.keys())

    rows = list(
        db.scalars(
            select(Alert)
            .where(Alert.organization_id == ctx.organization.id, Alert.project_id.in_(target_ids))
            .order_by(Alert.created_at.desc())
        ).all()
    )
    if status_filter:
        rows = [a for a in rows if a.status.upper() == status_filter.upper()]
    if severity:
        rows = [a for a in rows if a.severity.upper() == severity.upper()]
    return [_serialize_alert(a, visible.get(a.project_id).name if visible.get(a.project_id) else None) for a in rows]


@router.patch("/alerts/{alert_id}", response_model=AlertResponse)
def update_alert(
    alert_id: str,
    payload: AlertUpdateRequest,
    ctx: OrgContext = Depends(require_permission("alerts:manage")),
    db: Session = Depends(get_db),
) -> AlertResponse:
    """Acknowledge, assign, or resolve an alert belonging to an authorized project."""
    alert = db.get(Alert, alert_id)
    if alert is None or alert.organization_id != ctx.organization.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    project = get_authorized_project(db, ctx, alert.project_id)

    if payload.assigned_user_id is not None:
        if payload.assigned_user_id:
            member = db.scalar(
                select(OrganizationMember).where(
                    OrganizationMember.organization_id == ctx.organization.id,
                    OrganizationMember.user_id == payload.assigned_user_id,
                    OrganizationMember.status == "active",
                )
            )
            if member is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Assigned user is not an active member of this organization.",
                )
        alert.assigned_user_id = payload.assigned_user_id or None

    if payload.status:
        alert.status = payload.status
        now = utc_now()
        if payload.status == "ACKNOWLEDGED":
            alert.acknowledged_by_user_id = ctx.user.id
            alert.acknowledged_at = now
        elif payload.status == "RESOLVED":
            alert.resolved_by_user_id = ctx.user.id
            alert.resolved_at = now

    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="alert.updated",
        resource_type="alert",
        resource_id=alert.id,
        details={"status": alert.status, "assigned_user_id": alert.assigned_user_id},
        ip_address=ctx.client_ip,
    )
    db.commit()
    db.refresh(alert)
    return _serialize_alert(alert, project.name)


# ---------------------------------------------------------------------------
# Recommendations
# ---------------------------------------------------------------------------


@router.get("/recommendations", response_model=list[RecommendationResponse])
def list_org_recommendations(
    ctx: OrgContext = Depends(require_permission("risks:read")),
    db: Session = Depends(get_db),
) -> list[RecommendationResponse]:
    """List mitigation recommendations across visible projects."""
    visible = _visible_project_map(db, ctx)
    if not visible:
        return []
    rows = db.scalars(
        select(Recommendation)
        .where(
            Recommendation.organization_id == ctx.organization.id,
            Recommendation.project_id.in_(list(visible.keys())),
        )
        .order_by(Recommendation.created_at.desc())
    ).all()
    return [_serialize_rec(r) for r in rows]


@router.get("/projects/{project_id}/recommendations", response_model=list[RecommendationResponse])
def list_project_recommendations(
    project_id: str,
    ctx: OrgContext = Depends(require_permission("risks:read")),
    db: Session = Depends(get_db),
) -> list[RecommendationResponse]:
    """List mitigation recommendations for one project."""
    project = get_authorized_project(db, ctx, project_id)
    rows = db.scalars(
        select(Recommendation)
        .where(Recommendation.project_id == project.id)
        .order_by(Recommendation.created_at.desc())
    ).all()
    return [_serialize_rec(r) for r in rows]


@router.patch("/recommendations/{rec_id}", response_model=RecommendationResponse)
def update_recommendation(
    rec_id: str,
    payload: RecommendationUpdateRequest,
    ctx: OrgContext = Depends(require_permission("alerts:manage")),
    db: Session = Depends(get_db),
) -> RecommendationResponse:
    """Update recommendation workflow state."""
    rec = db.get(Recommendation, rec_id)
    if rec is None or rec.organization_id != ctx.organization.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recommendation not found.")
    _ = get_authorized_project(db, ctx, rec.project_id)
    rec.status = payload.status
    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="recommendation.updated",
        resource_type="recommendation",
        resource_id=rec.id,
        details={"status": rec.status},
        ip_address=ctx.client_ip,
    )
    db.commit()
    db.refresh(rec)
    return _serialize_rec(rec)


# ---------------------------------------------------------------------------
# Reports & Exports
# ---------------------------------------------------------------------------


@router.get("/reports/projects/{project_id}", response_model=None)
def export_project_report(
    project_id: str,
    format: str = Query(default="json", pattern="^(json|csv)$"),
    download: bool = Query(default=False),
    ctx: OrgContext = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
) -> Any:
    """Return a structured project risk summary report (JSON or downloadable CSV)."""
    if (format == "csv" or download) and "reports:export" not in ctx.permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing required permission: reports:export",
        )

    project = get_authorized_project(db, ctx, project_id)
    latest_pred = db.scalar(
        select(Prediction)
        .where(Prediction.project_id == project.id)
        .order_by(Prediction.created_at.desc())
    )
    alerts = db.scalars(select(Alert).where(Alert.project_id == project.id)).all()
    recs = db.scalars(select(Recommendation).where(Recommendation.project_id == project.id)).all()

    report_payload: dict[str, Any] = {
        "generated_at": utc_now().isoformat(),
        "organization": {"id": ctx.organization.id, "name": ctx.organization.name},
        "project": {
            "id": project.id,
            "code": project.code,
            "name": project.name,
            "status": project.status,
            "methodology": project.methodology,
            "planned_start_date": project.planned_start_date.isoformat(),
            "planned_end_date": project.planned_end_date.isoformat(),
            "planned_progress": project.planned_progress,
            "actual_progress": project.actual_progress,
            "planned_budget": project.planned_budget,
            "actual_cost_to_date": project.actual_cost_to_date,
        },
        "latest_prediction": _serialize_prediction(db, latest_pred).model_dump(mode="json")
        if latest_pred
        else None,
        "open_alerts_count": sum(1 for a in alerts if a.status in {"OPEN", "ACKNOWLEDGED"}),
        "alerts": [_serialize_alert(a, project.name).model_dump(mode="json") for a in alerts],
        "recommendations": [_serialize_rec(r).model_dump(mode="json") for r in recs],
    }

    if format == "csv" or download:
        record_audit_log(
            db,
            organization_id=ctx.organization.id,
            actor_user_id=ctx.user.id,
            action="report.exported",
            resource_type="project_report",
            resource_id=project.id,
            details={"format": format, "project_code": project.code},
            ip_address=ctx.client_ip,
        )
        db.commit()

    if format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "project_code",
                "project_name",
                "status",
                "planned_progress",
                "actual_progress",
                "risk_score",
                "risk_level",
                "delay_probability",
                "model_version",
                "open_alerts_count",
            ]
        )
        writer.writerow(
            [
                project.code,
                project.name,
                project.status,
                project.planned_progress,
                project.actual_progress,
                latest_pred.risk_score if latest_pred else "",
                latest_pred.risk_level if latest_pred else "",
                latest_pred.delay_probability if latest_pred else "",
                latest_pred.model_version if latest_pred else "",
                report_payload["open_alerts_count"],
            ]
        )
        return PlainTextResponse(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="projectpulse-{project.code.lower()}-risk-report.csv"'
            },
        )

    return report_payload


# ---------------------------------------------------------------------------
# Integrations & Notification Settings
# ---------------------------------------------------------------------------


@router.get("/integrations", response_model=list[IntegrationResponse])
def list_integrations(
    ctx: OrgContext = Depends(require_permission("integrations:read")),
    db: Session = Depends(get_db),
) -> list[IntegrationResponse]:
    """List external integrations configured for the organization."""
    rows = db.scalars(
        select(Integration)
        .where(Integration.organization_id == ctx.organization.id)
        .order_by(Integration.created_at.desc())
    ).all()
    return [
        IntegrationResponse(
            id=i.id,
            organization_id=i.organization_id,
            provider=i.provider,
            name=i.name,
            base_url=i.base_url,
            project_key=i.project_key,
            auth_mode=i.auth_mode,
            status=i.status,
            last_sync_at=i.last_sync_at,
            last_sync_status=i.last_sync_status,
            created_at=i.created_at,
        )
        for i in rows
    ]


@router.post("/integrations/jira/connect", response_model=IntegrationResponse, status_code=status.HTTP_201_CREATED)
def connect_jira_integration(
    payload: IntegrationConnectRequest,
    ctx: OrgContext = Depends(require_permission("integrations:manage")),
    db: Session = Depends(get_db),
) -> IntegrationResponse:
    """Register or update Jira Cloud metadata for the organization."""
    url = payload.base_url.strip()
    if not (url.startswith("https://") or url.startswith("http://")):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Jira base_url must start with https:// or http://.",
        )

    existing = db.scalar(
        select(Integration).where(
            Integration.organization_id == ctx.organization.id,
            Integration.provider == "jira",
        )
    )
    if existing is None:
        existing = Integration(
            organization_id=ctx.organization.id,
            provider="jira",
            name=payload.name.strip(),
            base_url=url,
            project_key=payload.project_key.strip().upper(),
            auth_mode=payload.auth_mode,
            status="CONFIGURED",
            config_json={"note": "Metadata saved; OAuth secret managed outside DB."},
            created_by_user_id=ctx.user.id,
        )
        db.add(existing)
    else:
        existing.name = payload.name.strip()
        existing.base_url = url
        existing.project_key = payload.project_key.strip().upper()
        existing.auth_mode = payload.auth_mode
        existing.status = "CONFIGURED"

    db.flush()
    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="integration.jira_configured",
        resource_type="integration",
        resource_id=existing.id,
        details={"base_url": existing.base_url, "project_key": existing.project_key},
        ip_address=ctx.client_ip,
    )
    db.commit()
    db.refresh(existing)
    return IntegrationResponse(
        id=existing.id,
        organization_id=existing.organization_id,
        provider=existing.provider,
        name=existing.name,
        base_url=existing.base_url,
        project_key=existing.project_key,
        auth_mode=existing.auth_mode,
        status=existing.status,
        last_sync_at=existing.last_sync_at,
        last_sync_status=existing.last_sync_status,
        created_at=existing.created_at,
    )


@router.post("/integrations/jira/sync", response_model=IntegrationResponse)
def sync_jira_integration(
    ctx: OrgContext = Depends(require_permission("integrations:manage")),
    db: Session = Depends(get_db),
) -> IntegrationResponse:
    """Validate integration state cleanly; does not fabricate remote Atlassian pulls."""
    integration = db.scalar(
        select(Integration).where(
            Integration.organization_id == ctx.organization.id,
            Integration.provider == "jira",
        )
    )
    if integration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No Jira integration is configured for this organization.",
        )

    integration.last_sync_at = utc_now()
    integration.last_sync_status = (
        "DRY_RUN_VALIDATED — Live Jira API credentials are not configured in this local environment."
    )
    record_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="integration.jira_sync_requested",
        resource_type="integration",
        resource_id=integration.id,
        details={"status": integration.last_sync_status},
        ip_address=ctx.client_ip,
    )
    db.commit()
    db.refresh(integration)
    return IntegrationResponse(
        id=integration.id,
        organization_id=integration.organization_id,
        provider=integration.provider,
        name=integration.name,
        base_url=integration.base_url,
        project_key=integration.project_key,
        auth_mode=integration.auth_mode,
        status=integration.status,
        last_sync_at=integration.last_sync_at,
        last_sync_status=integration.last_sync_status,
        created_at=integration.created_at,
    )


@router.get("/notifications/settings", response_model=NotificationPreferenceResponse)
def get_notification_settings(
    ctx: OrgContext = Depends(require_permission("organization:read")),
    db: Session = Depends(get_db),
) -> NotificationPreferenceResponse:
    """Get current user's notification preferences inside the organization."""
    pref = db.scalar(
        select(NotificationPreference).where(
            NotificationPreference.organization_id == ctx.organization.id,
            NotificationPreference.user_id == ctx.user.id,
        )
    )
    if pref is None:
        pref = NotificationPreference(
            organization_id=ctx.organization.id,
            user_id=ctx.user.id,
            in_app_enabled=True,
            email_enabled=True,
            min_severity="MEDIUM",
            digest_frequency="IMMEDIATE",
        )
        db.add(pref)
        db.commit()
        db.refresh(pref)

    return NotificationPreferenceResponse(
        id=pref.id,
        organization_id=pref.organization_id,
        user_id=pref.user_id,
        in_app_enabled=pref.in_app_enabled,
        email_enabled=pref.email_enabled,
        min_severity=pref.min_severity,
        digest_frequency=pref.digest_frequency,
        updated_at=pref.updated_at,
    )


@router.patch("/notifications/settings", response_model=NotificationPreferenceResponse)
def update_notification_settings(
    payload: NotificationPreferenceUpdate,
    ctx: OrgContext = Depends(require_permission("organization:read")),
    db: Session = Depends(get_db),
) -> NotificationPreferenceResponse:
    """Update current user's notification preferences inside the organization."""
    pref = db.scalar(
        select(NotificationPreference).where(
            NotificationPreference.organization_id == ctx.organization.id,
            NotificationPreference.user_id == ctx.user.id,
        )
    )
    if pref is None:
        pref = NotificationPreference(
            organization_id=ctx.organization.id,
            user_id=ctx.user.id,
        )
        db.add(pref)
        db.flush()

    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(pref, key, value)

    db.commit()
    db.refresh(pref)
    return NotificationPreferenceResponse(
        id=pref.id,
        organization_id=pref.organization_id,
        user_id=pref.user_id,
        in_app_enabled=pref.in_app_enabled,
        email_enabled=pref.email_enabled,
        min_severity=pref.min_severity,
        digest_frequency=pref.digest_frequency,
        updated_at=pref.updated_at,
    )
