"""Deterministic baseline risk scoring, alert generation, recommendations, and what-if simulation.

Note: Until Phase 5 trains and registers scikit-learn classifiers, this service computes
transparent, reproducible heuristic baseline scores strictly from stored project/task/sprint/resource
telemetry in MySQL, tagged with model_version='baseline-heuristic-0.1.0' and is_ml_model=False.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import ensure_utc, utc_now
from app.models.project import Project, Resource, Sprint, Task, TaskDependency
from app.models.risk import Alert, Prediction, ProjectSnapshot, Recommendation, RiskFactor

BASELINE_MODEL_VERSION = "baseline-heuristic-0.1.0"


def classify_risk_score(score: int) -> str:
    """Map 0-100 score to configured risk level."""
    if score >= settings.RISK_THRESHOLD_CRITICAL:
        return "CRITICAL"
    if score >= settings.RISK_THRESHOLD_HIGH:
        return "HIGH"
    if score >= settings.RISK_THRESHOLD_MEDIUM:
        return "MEDIUM"
    return "LOW"


def compute_project_telemetry_features(db: Session, project: Project) -> dict[str, float]:
    """Compute live point-in-time feature vector from stored project/task/sprint/resource records."""
    now = utc_now()
    tasks = db.scalars(select(Task).where(Task.project_id == project.id)).all()
    deps = db.scalars(select(TaskDependency).where(TaskDependency.project_id == project.id)).all()
    sprints = db.scalars(select(Sprint).where(Sprint.project_id == project.id)).all()
    resources = db.scalars(select(Resource).where(Resource.project_id == project.id)).all()

    start_dt = ensure_utc(project.planned_start_date) or now
    end_dt = ensure_utc(project.planned_end_date) or (now + timedelta(days=30))
    total_days = max(1.0, (end_dt - start_dt).total_seconds() / 86400.0)
    elapsed_days = max(0.0, (now - start_dt).total_seconds() / 86400.0)
    computed_planned = min(100.0, max(0.0, (elapsed_days / total_days) * 100.0))
    planned_progress = float(project.planned_progress if project.planned_progress > 0 else round(computed_planned, 2))

    total_tasks = len(tasks)
    if total_tasks > 0:
        done_tasks = sum(1 for t in tasks if t.status == "DONE")
        in_review_tasks = sum(1 for t in tasks if t.status == "IN_REVIEW")
        total_pts = max(1, sum(t.story_points for t in tasks))
        done_pts = sum(t.story_points for t in tasks if t.status == "DONE") + 0.5 * sum(
            t.story_points for t in tasks if t.status == "IN_REVIEW"
        )
        computed_actual = min(100.0, round((done_pts / total_pts) * 100.0, 2))
        actual_progress = float(project.actual_progress if project.actual_progress > 0 or done_tasks == 0 else computed_actual)
        if project.actual_progress == 0 and (done_tasks > 0 or in_review_tasks > 0):
            actual_progress = computed_actual

        overdue_count = sum(
            1
            for t in tasks
            if t.status != "DONE" and t.due_date is not None and (ensure_utc(t.due_date) or now) < now
        )
        blocked_ids = {d.blocked_task_id for d in deps if d.resolved_at is None}
        blocked_count = sum(
            1 for t in tasks if t.status != "DONE" and (t.status == "BLOCKED" or t.id in blocked_ids)
        )
        critical_open = sum(1 for t in tasks if t.status != "DONE" and t.priority == "CRITICAL")
        scope_changes = sum(1 for t in tasks if t.is_scope_change)
        reopened_tasks = sum(1 for t in tasks if t.reopened_count > 0)
        bug_tasks = sum(1 for t in tasks if t.task_type == "bug")
        open_ages = [
            max(0.0, (now - (ensure_utc(t.created_at) or now)).total_seconds() / 86400.0)
            for t in tasks
            if t.status != "DONE"
        ]
        completion_rate = done_tasks / total_tasks
        overdue_ratio = overdue_count / total_tasks
        blocked_ratio = blocked_count / total_tasks
        avg_task_age = sum(open_ages) / len(open_ages) if open_ages else 0.0
        reopen_rate = reopened_tasks / total_tasks
        defect_density = bug_tasks / total_tasks
        reassignment_count = sum(t.reassignment_count for t in tasks)
    else:
        actual_progress = float(project.actual_progress)
        completion_rate = actual_progress / 100.0
        overdue_count = 0
        overdue_ratio = 0.0
        blocked_count = 0
        blocked_ratio = 0.0
        critical_open = 0
        scope_changes = 0
        avg_task_age = 0.0
        reopen_rate = 0.0
        defect_density = 0.0
        reassignment_count = 0

    dependency_block_count = sum(1 for d in deps if d.resolved_at is None)

    if resources:
        total_cap = sum(max(1.0, r.weekly_capacity_hours) for r in resources)
        total_alloc = sum(max(0.0, r.allocated_hours) for r in resources)
        team_capacity_ratio = round(total_cap / max(1.0, total_alloc), 4)
    else:
        team_capacity_ratio = 1.0

    if sprints:
        plan_pts = sum(max(1, s.planned_points) for s in sprints)
        comp_pts = sum(max(0, s.completed_points) for s in sprints)
        sprint_completion_rate = round(min(1.2, comp_pts / max(1, plan_pts)), 4)
    else:
        sprint_completion_rate = round(actual_progress / max(1.0, planned_progress), 4) if planned_progress > 0 else 1.0

    days_remaining = int(round((end_dt - now).total_seconds() / 86400.0))
    progress_deviation = round(actual_progress - planned_progress, 2)
    schedule_variance = round(progress_deviation / 100.0, 4)

    return {
        "planned_progress": round(planned_progress, 2),
        "actual_progress": round(actual_progress, 2),
        "progress_deviation": progress_deviation,
        "completion_rate": round(completion_rate, 4),
        "overdue_task_count": float(overdue_count),
        "overdue_task_ratio": round(overdue_ratio, 4),
        "blocked_task_count": float(blocked_count),
        "blocked_task_ratio": round(blocked_ratio, 4),
        "critical_open_tasks": float(critical_open),
        "average_task_age": round(avg_task_age, 2),
        "scope_change_count": float(scope_changes),
        "team_capacity_ratio": team_capacity_ratio,
        "reassignment_count": float(reassignment_count),
        "dependency_block_count": float(dependency_block_count),
        "days_remaining": float(days_remaining),
        "schedule_variance": schedule_variance,
        "previous_release_slip_rate": round(float(project.previous_release_slip_rate), 4),
        "sprint_completion_rate": sprint_completion_rate,
        "task_reopen_rate": round(reopen_rate, 4),
        "defect_density": round(defect_density, 4),
    }


def score_features_baseline(features: dict[str, float]) -> tuple[float, int, str, list[dict[str, Any]]]:
    """Compute transparent additive risk probability, score, level, and feature drivers."""
    import math

    # Log-odds contributions centered around neutral baseline (-1.35 intercept ~= 0.21 prior)
    contributions: list[tuple[str, float, float, str]] = []

    prog_dev = features["progress_deviation"]
    c_prog = max(-0.9, min(1.4, -prog_dev * 0.045))
    contributions.append(
        (
            "progress_deviation",
            prog_dev,
            c_prog,
            "Actual progress trails planned schedule." if c_prog > 0 else "Actual progress is tracking ahead of or near plan.",
        )
    )

    overdue_ratio = features["overdue_task_ratio"]
    c_overdue = min(1.3, overdue_ratio * 4.2) - 0.15
    contributions.append(
        (
            "overdue_task_ratio",
            overdue_ratio,
            c_overdue,
            "High proportion of overdue tasks elevates deadline slip risk." if c_overdue > 0 else "Overdue task ratio remains low.",
        )
    )

    blocked_ratio = features["blocked_task_ratio"]
    c_blocked = min(1.1, blocked_ratio * 3.8) - 0.10
    contributions.append(
        (
            "blocked_task_ratio",
            blocked_ratio,
            c_blocked,
            "Blocked tasks and unresolved dependencies are slowing delivery." if c_blocked > 0 else "Dependency blockers are minimal.",
        )
    )

    cap_ratio = features["team_capacity_ratio"]
    c_cap = max(-0.45, min(1.0, (1.0 - cap_ratio) * 1.8))
    contributions.append(
        (
            "team_capacity_ratio",
            cap_ratio,
            c_cap,
            "Team capacity utilization is strained relative to allocated hours." if c_cap > 0 else "Available team capacity supports current workload.",
        )
    )

    sprint_comp = features["sprint_completion_rate"]
    c_sprint = max(-0.45, min(1.0, (0.85 - sprint_comp) * 1.9))
    contributions.append(
        (
            "sprint_completion_rate",
            sprint_comp,
            c_sprint,
            "Sprint completion velocity is below target commitment." if c_sprint > 0 else "Sprint completion rate supports schedule adherence.",
        )
    )

    scope_cnt = features["scope_change_count"]
    c_scope = min(0.8, scope_cnt * 0.12) - 0.10
    contributions.append(
        (
            "scope_change_count",
            scope_cnt,
            c_scope,
            "Added scope changes increase remaining delivery burden." if c_scope > 0 else "Release scope remains well contained.",
        )
    )

    prev_slip = features["previous_release_slip_rate"]
    c_prev = (prev_slip - 0.2) * 1.2
    contributions.append(
        (
            "previous_release_slip_rate",
            prev_slip,
            c_prev,
            "Historical release slip tendency adds schedule risk." if c_prev > 0 else "Strong historical release delivery track record.",
        )
    )

    logit = -1.15 + sum(c for _, _, c, _ in contributions)
    prob = round(1.0 / (1.0 + math.exp(-logit)), 4)
    score = int(round(prob * 100))
    level = classify_risk_score(score)

    drivers = sorted(
        [
            {
                "feature_name": name,
                "feature_value": round(float(val), 4),
                "contribution_score": round(float(contrib), 4),
                "direction": "positive" if contrib >= 0 else "negative",
                "explanation": desc,
            }
            for name, val, contrib, desc in contributions
        ],
        key=lambda item: abs(item["contribution_score"]),
        reverse=True,
    )
    return prob, score, level, drivers


def _upsert_open_alert(
    db: Session,
    *,
    project: Project,
    prediction: Prediction,
    alert_type: str,
    rule_code: str,
    severity: str,
    title: str,
    description: str,
) -> Alert | None:
    """Create an alert unless an identical OPEN dedup_key already exists for this project."""
    dedup_key = f"{project.id}:{rule_code}"
    existing = db.scalar(
        select(Alert).where(
            Alert.project_id == project.id,
            Alert.dedup_key == dedup_key,
            Alert.status == "OPEN",
        )
    )
    if existing is not None:
        return None
    alert = Alert(
        organization_id=project.organization_id,
        project_id=project.id,
        prediction_id=prediction.id,
        alert_type=alert_type,
        rule_code=rule_code,
        severity=severity,
        title=title,
        description=description,
        dedup_key=dedup_key,
        status="OPEN",
    )
    db.add(alert)
    return alert


def run_project_risk_assessment(db: Session, project: Project) -> Prediction:
    """Create snapshot, baseline prediction, drivers, deduplicated alerts, and recommendations."""
    features = compute_project_telemetry_features(db, project)
    prob, score, level, drivers = score_features_baseline(features)

    snap = ProjectSnapshot(
        organization_id=project.organization_id,
        project_id=project.id,
        features_json=features,
        planned_progress=features["planned_progress"],
        actual_progress=features["actual_progress"],
        overdue_task_ratio=features["overdue_task_ratio"],
        blocked_task_ratio=features["blocked_task_ratio"],
        team_capacity_ratio=features["team_capacity_ratio"],
    )
    db.add(snap)
    db.flush()

    prediction = Prediction(
        organization_id=project.organization_id,
        project_id=project.id,
        snapshot_id=snap.id,
        delay_probability=prob,
        risk_score=score,
        risk_level=level,
        predicted_delay=score >= settings.RISK_THRESHOLD_HIGH,
        model_version=BASELINE_MODEL_VERSION,
        is_ml_model=False,
        data_freshness="live_mysql",
        prediction_status="COMPLETED",
    )
    db.add(prediction)
    db.flush()

    for d in drivers:
        db.add(
            RiskFactor(
                organization_id=project.organization_id,
                prediction_id=prediction.id,
                feature_name=d["feature_name"],
                feature_value=d["feature_value"],
                contribution_score=d["contribution_score"],
                direction=d["direction"],
                explanation=d["explanation"],
            )
        )

    # Rule-based & risk-threshold early warnings with deduplication
    if score >= settings.RISK_THRESHOLD_CRITICAL:
        _upsert_open_alert(
            db,
            project=project,
            prediction=prediction,
            alert_type="BASELINE_RISK",
            rule_code="CRITICAL_RISK_SCORE",
            severity="CRITICAL",
            title=f"Critical delay risk detected ({score}/100)",
            description=f"Project '{project.name}' reached a CRITICAL baseline risk score of {score}/100.",
        )
    elif score >= settings.RISK_THRESHOLD_HIGH:
        _upsert_open_alert(
            db,
            project=project,
            prediction=prediction,
            alert_type="BASELINE_RISK",
            rule_code="HIGH_RISK_SCORE",
            severity="HIGH",
            title=f"Elevated delay risk detected ({score}/100)",
            description=f"Project '{project.name}' has HIGH baseline delay risk ({score}/100).",
        )

    if features["progress_deviation"] <= -15.0:
        _upsert_open_alert(
            db,
            project=project,
            prediction=prediction,
            alert_type="RULE_BASED",
            rule_code="PROGRESS_BEHIND_15PCT",
            severity="HIGH",
            title="Actual progress >15 pts behind schedule",
            description=f"Progress deviation is {features['progress_deviation']:.1f} percentage points.",
        )
    if features["overdue_task_ratio"] > 0.20:
        _upsert_open_alert(
            db,
            project=project,
            prediction=prediction,
            alert_type="RULE_BASED",
            rule_code="OVERDUE_TASKS_GT_20PCT",
            severity="HIGH",
            title="Overdue tasks exceed 20% threshold",
            description=f"Overdue task ratio is {features['overdue_task_ratio'] * 100:.1f}%.",
        )
    if features["blocked_task_ratio"] > 0.15:
        _upsert_open_alert(
            db,
            project=project,
            prediction=prediction,
            alert_type="RULE_BASED",
            rule_code="BLOCKED_TASKS_GT_15PCT",
            severity="MEDIUM",
            title="Blocked tasks exceed 15% threshold",
            description=f"Blocked task ratio is {features['blocked_task_ratio'] * 100:.1f}%.",
        )
    if features["team_capacity_ratio"] < 1.0:
        _upsert_open_alert(
            db,
            project=project,
            prediction=prediction,
            alert_type="RULE_BASED",
            rule_code="CAPACITY_OVER_100PCT",
            severity="HIGH",
            title="Team allocation exceeds 100% capacity",
            description=f"Team capacity ratio is {features['team_capacity_ratio']:.2f} (< 1.00).",
        )

    # Deterministic auditable recommendations
    rec_templates = [
        (
            features["overdue_task_ratio"] > 0.15,
            "High overdue task ratio",
            f"{int(features['overdue_task_count'])} tasks are overdue.",
            "Review overdue task ownership, clear blockers, and reprioritize critical-path items.",
            "CRITICAL" if features["overdue_task_ratio"] > 0.25 else "HIGH",
        ),
        (
            features["team_capacity_ratio"] < 1.0,
            "Low available team capacity",
            f"Team capacity ratio is {features['team_capacity_ratio']:.2f}.",
            "Rebalance task assignments or add temporary engineering capacity to overloaded roles.",
            "HIGH",
        ),
        (
            features["blocked_task_ratio"] > 0.10 or features["dependency_block_count"] > 0,
            "Dependency blockers",
            f"{int(features['dependency_block_count'])} dependency blockers remain unresolved.",
            "Escalate blocked dependencies and decouple downstream sprint tasks.",
            "HIGH",
        ),
        (
            features["scope_change_count"] > 2,
            "Scope expansion",
            f"{int(features['scope_change_count'])} scope-change tasks added.",
            "Conduct scope review and defer non-essential items to a post-release backlog.",
            "MEDIUM",
        ),
        (
            features["sprint_completion_rate"] < 0.80,
            "Low sprint completion velocity",
            f"Sprint completion rate is {features['sprint_completion_rate'] * 100:.1f}%.",
            "Re-estimate remaining backlog points and calibrate next sprint commitment.",
            "MEDIUM",
        ),
    ]
    for cond, factor, expl, action, prio in rec_templates:
        if cond:
            existing_rec = db.scalar(
                select(Recommendation).where(
                    Recommendation.project_id == project.id,
                    Recommendation.risk_factor == factor,
                    Recommendation.status == "OPEN",
                )
            )
            if existing_rec is None:
                db.add(
                    Recommendation(
                        organization_id=project.organization_id,
                        project_id=project.id,
                        prediction_id=prediction.id,
                        risk_factor=factor,
                        explanation=expl,
                        suggested_action=action,
                        priority=prio,
                        status="OPEN",
                        follow_up_date=utc_now() + timedelta(days=7),
                    )
                )

    db.commit()
    db.refresh(prediction)
    return prediction
