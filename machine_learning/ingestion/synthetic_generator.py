"""Configurable, leakage-free synthetic software project data generator.

Generates internally consistent multi-table project execution histories
(organizations, projects, releases, sprints, resources, tasks, dependencies,
task status histories, and point-in-time historical snapshots) strictly
labeled with data_origin='synthetic' and is_synthetic=True.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from machine_learning.config import PROJECT_ROOT, SYNTHETIC_DATA_DIR

PROJECT_TYPES: tuple[str, ...] = (
    "agile_software",
    "web_app",
    "mobile_app",
    "api_service",
    "enterprise_software",
    "maintenance",
)

SCENARIOS: tuple[str, ...] = (
    "on_time",
    "delayed",
    "resource_shortage",
    "increasing_overdue_tasks",
    "scope_creep",
    "blocked_dependencies",
    "sprint_slippage",
    "quality_issues",
    "budget_overrun",
    "recovery_after_intervention",
)

SCENARIO_WEIGHTS: tuple[float, ...] = (
    0.26,  # on_time
    0.12,  # delayed
    0.09,  # resource_shortage
    0.09,  # increasing_overdue_tasks
    0.09,  # scope_creep
    0.08,  # blocked_dependencies
    0.08,  # sprint_slippage
    0.06,  # quality_issues
    0.05,  # budget_overrun
    0.08,  # recovery_after_intervention
)

ROLES: tuple[str, ...] = (
    "Backend Engineer",
    "Frontend Engineer",
    "Full-Stack Engineer",
    "QA Engineer",
    "DevOps Engineer",
    "Tech Lead",
)

PRIORITIES: tuple[str, ...] = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
TASK_TYPES: tuple[str, ...] = ("story", "task", "bug", "epic")


@dataclass(frozen=True)
class SyntheticGenerationConfig:
    """Configuration parameters for deterministic synthetic dataset generation."""

    seed: int = 42
    num_projects: int = 1200
    num_organizations: int = 25
    min_snapshots_per_project: int = 10
    max_snapshots_per_project: int = 16
    min_tasks_per_project: int = 24
    max_tasks_per_project: int = 42
    min_resources_per_project: int = 4
    max_resources_per_project: int = 7
    tolerance_days: int = 0
    incomplete_project_ratio: float = 0.05
    start_date_min: str = "2023-01-02"
    reference_now: str = "2026-11-28"


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc).isoformat()


def _scenario_profile(scenario: str, rng: np.random.Generator) -> dict[str, Any]:
    """Return stochastic behavioral parameters for a project execution scenario."""
    base: dict[str, Any] = {
        "will_delay_prob": 0.12,
        "delay_days_range": (3, 28),
        "early_days_range": (-7, 0),
        "completion_speed": float(rng.uniform(0.95, 1.10)),
        "overdue_rate": float(rng.uniform(0.03, 0.10)),
        "blocked_rate": float(rng.uniform(0.02, 0.08)),
        "scope_creep_ratio": float(rng.uniform(0.04, 0.12)),
        "reopen_prob": float(rng.uniform(0.03, 0.08)),
        "bug_ratio": float(rng.uniform(0.10, 0.18)),
        "capacity_factor": float(rng.uniform(0.98, 1.20)),
        "reassignment_prob": float(rng.uniform(0.04, 0.10)),
        "budget_burn_multiplier": float(rng.uniform(0.92, 1.05)),
        "sprint_completion_base": float(rng.uniform(0.84, 0.98)),
        "recovery_midpoint": False,
    }
    if scenario == "on_time":
        base["will_delay_prob"] = 0.05
    elif scenario == "delayed":
        base.update(
            {
                "will_delay_prob": 0.90,
                "delay_days_range": (10, 45),
                "completion_speed": float(rng.uniform(0.62, 0.80)),
                "overdue_rate": float(rng.uniform(0.22, 0.40)),
                "blocked_rate": float(rng.uniform(0.10, 0.22)),
                "sprint_completion_base": float(rng.uniform(0.55, 0.74)),
            }
        )
    elif scenario == "resource_shortage":
        base.update(
            {
                "will_delay_prob": 0.82,
                "delay_days_range": (8, 38),
                "completion_speed": float(rng.uniform(0.66, 0.84)),
                "capacity_factor": float(rng.uniform(0.55, 0.78)),
                "overdue_rate": float(rng.uniform(0.18, 0.34)),
                "reassignment_prob": float(rng.uniform(0.15, 0.28)),
                "sprint_completion_base": float(rng.uniform(0.58, 0.76)),
            }
        )
    elif scenario == "increasing_overdue_tasks":
        base.update(
            {
                "will_delay_prob": 0.85,
                "delay_days_range": (7, 35),
                "completion_speed": float(rng.uniform(0.68, 0.83)),
                "overdue_rate": float(rng.uniform(0.28, 0.48)),
                "sprint_completion_base": float(rng.uniform(0.60, 0.78)),
            }
        )
    elif scenario == "scope_creep":
        base.update(
            {
                "will_delay_prob": 0.80,
                "delay_days_range": (9, 42),
                "completion_speed": float(rng.uniform(0.72, 0.88)),
                "scope_creep_ratio": float(rng.uniform(0.25, 0.45)),
                "overdue_rate": float(rng.uniform(0.16, 0.30)),
                "sprint_completion_base": float(rng.uniform(0.62, 0.78)),
            }
        )
    elif scenario == "blocked_dependencies":
        base.update(
            {
                "will_delay_prob": 0.84,
                "delay_days_range": (10, 40),
                "completion_speed": float(rng.uniform(0.65, 0.82)),
                "blocked_rate": float(rng.uniform(0.22, 0.38)),
                "overdue_rate": float(rng.uniform(0.18, 0.32)),
                "sprint_completion_base": float(rng.uniform(0.58, 0.76)),
            }
        )
    elif scenario == "sprint_slippage":
        base.update(
            {
                "will_delay_prob": 0.83,
                "delay_days_range": (8, 36),
                "completion_speed": float(rng.uniform(0.66, 0.82)),
                "sprint_completion_base": float(rng.uniform(0.45, 0.68)),
                "overdue_rate": float(rng.uniform(0.20, 0.35)),
            }
        )
    elif scenario == "quality_issues":
        base.update(
            {
                "will_delay_prob": 0.78,
                "delay_days_range": (6, 32),
                "completion_speed": float(rng.uniform(0.70, 0.86)),
                "reopen_prob": float(rng.uniform(0.18, 0.34)),
                "bug_ratio": float(rng.uniform(0.28, 0.44)),
                "overdue_rate": float(rng.uniform(0.14, 0.28)),
                "sprint_completion_base": float(rng.uniform(0.62, 0.78)),
            }
        )
    elif scenario == "budget_overrun":
        base.update(
            {
                "will_delay_prob": 0.72,
                "delay_days_range": (6, 30),
                "completion_speed": float(rng.uniform(0.73, 0.88)),
                "budget_burn_multiplier": float(rng.uniform(1.22, 1.55)),
                "capacity_factor": float(rng.uniform(0.75, 0.92)),
                "overdue_rate": float(rng.uniform(0.14, 0.26)),
            }
        )
    elif scenario == "recovery_after_intervention":
        base.update(
            {
                "will_delay_prob": 0.28,
                "delay_days_range": (3, 16),
                "completion_speed": float(rng.uniform(0.88, 1.04)),
                "overdue_rate": float(rng.uniform(0.16, 0.26)),
                "blocked_rate": float(rng.uniform(0.12, 0.22)),
                "capacity_factor": float(rng.uniform(0.78, 0.95)),
                "sprint_completion_base": float(rng.uniform(0.68, 0.82)),
                "recovery_midpoint": True,
            }
        )
    return base


def _task_status_as_of(events: list[tuple[datetime, str]], as_of: datetime) -> str:
    """Return latest status of a task at or before as_of timestamp."""
    status = "TODO"
    for ts, next_status in events:
        if ts <= as_of:
            status = next_status
        else:
            break
    return status


def _compute_project_snapshot_row(
    *,
    snapshot_id: str,
    org_id: str,
    project_id: str,
    release_id: str,
    snap_ts: datetime,
    planned_start: datetime,
    baseline_deadline: datetime,
    baseline_duration_days: int,
    prev_slip_rate: float,
    base_weekly_capacity: float,
    n_resources: int,
    project_resource_ids: list[str],
    project_tasks: list[dict[str, Any]],
    task_events_map: dict[str, list[tuple[datetime, str]]],
    project_deps: list[dict[str, Any]],
    project_sprints: list[dict[str, Any]],
    reassignment_timestamps: list[datetime],
    is_completed: bool,
    release_delayed: int | None,
) -> dict[str, Any] | None:
    """Compute one point-in-time snapshot strictly from events at or before snap_ts."""
    visible_tasks = [t for t in project_tasks if t["_created_dt"] <= snap_ts]
    total_tasks_t = len(visible_tasks)
    if total_tasks_t == 0:
        return None

    total_points_t = sum(t["story_points"] for t in visible_tasks)
    done_count = 0
    done_points = 0.0
    overdue_count = 0
    blocked_count = 0
    critical_open = 0
    age_sum = 0.0
    open_count = 0
    scope_changes_t = 0
    reopened_t = 0
    bug_count_t = 0
    assignee_open_pts: dict[str, int] = {rid: 0 for rid in project_resource_ids}

    active_dep_blocks = 0
    blocked_by_dep_ids: set[str] = set()
    for dep in project_deps:
        if dep["_created_dt"] <= snap_ts and (dep["_resolved_dt"] is None or dep["_resolved_dt"] > snap_ts):
            active_dep_blocks += 1
            blocked_by_dep_ids.add(dep["blocked_task_id"])

    for t in visible_tasks:
        st_t = _task_status_as_of(task_events_map[t["task_id"]], snap_ts)
        if t["is_scope_change"]:
            scope_changes_t += 1
        if t["task_type"] == "bug":
            bug_count_t += 1
        if any(ts <= snap_ts and s == "REOPENED" for ts, s in task_events_map[t["task_id"]]):
            reopened_t += 1

        if st_t == "DONE":
            done_count += 1
            done_points += t["story_points"]
        else:
            open_count += 1
            age_sum += max(0.0, (snap_ts - t["_created_dt"]).days)
            assignee_open_pts[t["assignee_resource_id"]] = (
                assignee_open_pts.get(t["assignee_resource_id"], 0) + t["story_points"]
            )
            if st_t == "IN_REVIEW":
                done_points += 0.5 * t["story_points"]
            if t["_due_dt"] < snap_ts:
                overdue_count += 1
            if st_t == "BLOCKED" or t["task_id"] in blocked_by_dep_ids:
                blocked_count += 1
            if t["priority"] == "CRITICAL":
                critical_open += 1

    planned_prog = float(
        np.clip((snap_ts - planned_start).days / max(1, baseline_duration_days) * 100.0, 0.0, 100.0)
    )
    actual_prog = float(np.clip(done_points / max(1.0, float(total_points_t)) * 100.0, 0.0, 100.0))
    prog_dev = actual_prog - planned_prog
    completion_rate = done_count / total_tasks_t
    overdue_ratio = overdue_count / total_tasks_t
    blocked_ratio = blocked_count / total_tasks_t
    avg_task_age = age_sum / open_count if open_count > 0 else 0.0

    remaining_pts = max(0.0, float(total_points_t) - done_points)
    weeks_left = max(1.0, (baseline_deadline - snap_ts).days / 7.0)
    req_weekly_hours = (remaining_pts * 12.0) / weeks_left
    avail_weekly_hours = max(20.0, (base_weekly_capacity * 0.65) * n_resources)
    team_cap_ratio = float(np.clip(avail_weekly_hours / max(1.0, req_weekly_hours), 0.25, 2.00))
    avg_assignee_workload = float(np.mean(list(assignee_open_pts.values()))) if assignee_open_pts else 0.0

    reassignments_t = sum(1 for ts in reassignment_timestamps if ts <= snap_ts)
    days_remaining = (baseline_deadline - snap_ts).days
    schedule_variance = (actual_prog - planned_prog) / 100.0

    ended_sprints = [sp for sp in project_sprints if sp["_end_dt"] <= snap_ts]
    if ended_sprints:
        sp_plan_sum = sum(sp["planned_points"] for sp in ended_sprints)
        sp_comp_sum = sum(sp["completed_points"] for sp in ended_sprints)
        sprint_comp_rate = float(np.clip(sp_comp_sum / max(1, sp_plan_sum), 0.0, 1.20))
    else:
        sprint_comp_rate = float(np.clip(actual_prog / max(1.0, planned_prog), 0.0, 1.15)) if planned_prog > 0 else 1.0

    reopen_rate = reopened_t / total_tasks_t
    defect_density = bug_count_t / total_tasks_t

    return {
        "snapshot_id": snapshot_id,
        "organization_id": org_id,
        "project_id": project_id,
        "release_id": release_id,
        "snapshot_timestamp": _iso(snap_ts),
        "planned_progress": round(planned_prog, 2),
        "actual_progress": round(actual_prog, 2),
        "progress_deviation": round(prog_dev, 2),
        "completion_rate": round(completion_rate, 4),
        "overdue_task_count": overdue_count,
        "overdue_task_ratio": round(overdue_ratio, 4),
        "blocked_task_count": blocked_count,
        "blocked_task_ratio": round(blocked_ratio, 4),
        "critical_open_tasks": critical_open,
        "average_task_age": round(avg_task_age, 2),
        "scope_change_count": scope_changes_t,
        "team_capacity_ratio": round(team_cap_ratio, 4),
        "assignee_workload": round(avg_assignee_workload, 2),
        "reassignment_count": reassignments_t,
        "dependency_block_count": active_dep_blocks,
        "days_remaining": days_remaining,
        "schedule_variance": round(schedule_variance, 4),
        "previous_release_slip_rate": prev_slip_rate,
        "sprint_completion_rate": round(sprint_comp_rate, 4),
        "task_reopen_rate": round(reopen_rate, 4),
        "defect_density": round(defect_density, 4),
        "is_completed_project": is_completed,
        "release_delayed": release_delayed,
        "data_origin": "synthetic",
        "is_synthetic": True,
    }


def generate_synthetic_datasets(
    config: SyntheticGenerationConfig | None = None,
    output_dir: Path | None = SYNTHETIC_DATA_DIR,
) -> dict[str, Any]:
    """Generate synthetic project tables, snapshots, and manifest."""
    cfg = config or SyntheticGenerationConfig()
    rng = np.random.default_rng(cfg.seed)
    start_min = datetime.fromisoformat(cfg.start_date_min)
    ref_now = datetime.fromisoformat(cfg.reference_now)

    projects_rows: list[dict[str, Any]] = []
    releases_rows: list[dict[str, Any]] = []
    sprints_rows: list[dict[str, Any]] = []
    resources_rows: list[dict[str, Any]] = []
    tasks_rows: list[dict[str, Any]] = []
    dependencies_rows: list[dict[str, Any]] = []
    status_history_rows: list[dict[str, Any]] = []
    snapshots_rows: list[dict[str, Any]] = []

    sprint_seq = 1
    resource_seq = 1
    task_seq = 1
    dep_seq = 1
    hist_seq = 1
    snapshot_seq = 1

    for idx in range(1, cfg.num_projects + 1):
        project_id = f"SYN-PRJ-{idx:04d}"
        release_id = f"SYN-REL-{idx:04d}"
        org_id = f"SYN-ORG-{((idx - 1) % cfg.num_organizations) + 1:03d}"
        project_type = str(rng.choice(PROJECT_TYPES))
        methodology = "kanban" if project_type == "maintenance" and rng.random() < 0.45 else "agile_scrum"
        scenario = str(rng.choice(SCENARIOS, p=SCENARIO_WEIGHTS))
        profile = _scenario_profile(scenario, rng)

        is_completed = bool(rng.random() >= cfg.incomplete_project_ratio)
        duration_weeks = int(rng.integers(8, 25))
        baseline_duration_days = duration_weeks * 7

        if is_completed:
            max_offset_days = max(30, (ref_now - start_min).days - baseline_duration_days - 55)
            start_offset = int(rng.integers(0, max_offset_days))
            planned_start = start_min + timedelta(days=start_offset)
        else:
            # Ongoing project started recently so baseline deadline is near or after reference_now
            recent_offset = int(rng.integers(14, max(21, baseline_duration_days - 7)))
            planned_start = ref_now - timedelta(days=recent_offset)

        baseline_deadline = planned_start + timedelta(days=baseline_duration_days)

        will_delay = bool(rng.random() < profile["will_delay_prob"])
        if is_completed:
            if will_delay:
                d_lo, d_hi = profile["delay_days_range"]
                delay_days = int(rng.integers(d_lo, d_hi + 1))
            else:
                e_lo, e_hi = profile["early_days_range"]
                delay_days = int(rng.integers(e_lo, e_hi + 1))
            actual_end = baseline_deadline + timedelta(days=delay_days)
            if actual_end > ref_now:
                actual_end = ref_now - timedelta(days=1)
                delay_days = (actual_end - baseline_deadline).days
            release_delayed: int | None = 1 if delay_days > cfg.tolerance_days else 0
            horizon_end = actual_end
        else:
            actual_end = None
            release_delayed = None
            horizon_end = ref_now

        planned_budget = round(float(rng.uniform(60_000, 650_000)), 2)
        prev_slip_rate = round(
            float(np.clip(rng.beta(2.0, 5.0) + (0.14 if will_delay else -0.04), 0.0, 0.85)),
            4,
        )

        # Generate team resources for this project
        n_resources = int(rng.integers(cfg.min_resources_per_project, cfg.max_resources_per_project + 1))
        project_resource_ids: list[str] = []
        base_weekly_capacity = 36.0 * profile["capacity_factor"]
        for r_i in range(n_resources):
            res_id = f"SYN-RES-{resource_seq:05d}"
            resource_seq += 1
            project_resource_ids.append(res_id)
            weekly_cap = round(float(rng.uniform(28.0, 40.0)), 1)
            alloc_hours = round(float(np.clip(weekly_cap / max(0.45, profile["capacity_factor"]) * rng.uniform(0.85, 1.15), 16.0, 58.0)), 1)
            resources_rows.append(
                {
                    "resource_id": res_id,
                    "organization_id": org_id,
                    "project_id": project_id,
                    "member_code": f"EMP-{((idx * 17 + r_i) % 900) + 100}",
                    "role": str(rng.choice(ROLES)),
                    "weekly_capacity_hours": weekly_cap,
                    "allocated_hours": alloc_hours,
                    "effective_from": _iso(planned_start),
                    "effective_to": _iso(actual_end),
                    "data_origin": "synthetic",
                    "is_synthetic": True,
                }
            )

        # Generate consecutive 2-week sprints
        n_sprints = max(2, (horizon_end - planned_start).days // 14 + 1)
        project_sprints: list[dict[str, Any]] = []
        for s_i in range(n_sprints):
            sp_id = f"SYN-SPR-{sprint_seq:05d}"
            sprint_seq += 1
            sp_start = planned_start + timedelta(days=s_i * 14)
            sp_end = sp_start + timedelta(days=13)
            sp_planned_pts = int(rng.integers(24, 56))
            comp_ratio = profile["sprint_completion_base"]
            if profile["recovery_midpoint"] and s_i >= n_sprints // 2:
                comp_ratio = min(1.0, comp_ratio + 0.20)
            comp_ratio = float(np.clip(comp_ratio + rng.normal(0.0, 0.06), 0.25, 1.05))
            sp_completed_pts = int(round(sp_planned_pts * comp_ratio)) if sp_end <= horizon_end else int(round(sp_planned_pts * comp_ratio * 0.5))
            sp_status = "COMPLETED" if sp_end <= horizon_end else "ACTIVE"
            sp_row = {
                "sprint_id": sp_id,
                "organization_id": org_id,
                "project_id": project_id,
                "sprint_number": s_i + 1,
                "start_date": _iso(sp_start),
                "end_date": _iso(sp_end),
                "planned_points": sp_planned_pts,
                "completed_points": sp_completed_pts,
                "status": sp_status,
                "data_origin": "synthetic",
                "is_synthetic": True,
                "_start_dt": sp_start,
                "_end_dt": sp_end,
            }
            project_sprints.append(sp_row)
            sprints_rows.append({k: v for k, v in sp_row.items() if not k.startswith("_")})

        # Generate tasks and chronological status transitions
        n_tasks = int(rng.integers(cfg.min_tasks_per_project, cfg.max_tasks_per_project + 1))
        n_scope_changes = max(0, int(round(n_tasks * profile["scope_creep_ratio"])))
        project_tasks: list[dict[str, Any]] = []
        task_events_map: dict[str, list[tuple[datetime, str]]] = {}
        reassignment_timestamps: list[datetime] = []

        total_span_days = max(14, (horizon_end - planned_start).days)
        midpoint_dt = planned_start + timedelta(days=total_span_days // 2)

        baseline_sprints = max(2, baseline_duration_days // 14)
        for t_i in range(n_tasks):
            t_id = f"SYN-TSK-{task_seq:06d}"
            task_seq += 1
            is_scope_change = t_i >= (n_tasks - n_scope_changes)
            if is_scope_change:
                created_offset = int(rng.integers(max(7, total_span_days // 4), max(8, int(total_span_days * 0.85))))
                created_at = planned_start + timedelta(days=created_offset)
                if created_at >= horizon_end:
                    created_at = horizon_end - timedelta(days=2)
                sprint_idx = min(len(project_sprints) - 1, max(0, (created_at - planned_start).days // 14))
                due_date = min(baseline_deadline, created_at + timedelta(days=int(rng.integers(7, 21))))
                work_start_base = created_at
            else:
                # Spread planned backlog tasks across baseline sprints so progress tracks schedule realistically
                planned_sprint_idx = min(len(project_sprints) - 1, (t_i * baseline_sprints) // max(1, n_tasks - n_scope_changes))
                created_offset = int(rng.integers(0, max(2, min(10, total_span_days // 4))))
                created_at = planned_start + timedelta(days=created_offset)
                if created_at >= horizon_end:
                    created_at = horizon_end - timedelta(days=2)
                sprint_idx = planned_sprint_idx
                sp_start_dt = project_sprints[sprint_idx]["_start_dt"]
                sp_end_dt = project_sprints[sprint_idx]["_end_dt"]
                due_date = min(baseline_deadline, sp_end_dt)
                work_start_base = max(created_at, sp_start_dt)

            if due_date <= created_at:
                due_date = created_at + timedelta(days=3)

            sprint_id = project_sprints[sprint_idx]["sprint_id"]
            assignee_id = str(rng.choice(project_resource_ids))

            is_bug = rng.random() < profile["bug_ratio"]
            task_type = "bug" if is_bug else str(rng.choice(("story", "task", "epic"), p=(0.48, 0.44, 0.08)))
            priority = str(rng.choice(PRIORITIES, p=(0.15, 0.42, 0.28, 0.15)))
            story_points = int(rng.choice((1, 2, 3, 5, 8, 13), p=(0.12, 0.22, 0.28, 0.22, 0.12, 0.04)))

            # Build chronological status history for this task
            events: list[tuple[datetime, str]] = [(created_at, "TODO")]
            start_lag = int(rng.integers(1, 5))
            in_prog_dt = work_start_base + timedelta(days=start_lag)

            reopened_count = 0
            reassigned_count = 0
            if rng.random() < profile["reassignment_prob"]:
                reassigned_count = 1
                r_ts = min(horizon_end, work_start_base + timedelta(days=int(rng.integers(1, 10))))
                reassignment_timestamps.append(r_ts)

            # Decide whether task reaches DONE by horizon_end
            if is_completed:
                task_finishes = rng.random() < (0.98 if not will_delay else 0.86)
            else:
                elapsed_frac = (horizon_end - work_start_base).days / max(1, (due_date - work_start_base).days)
                task_finishes = rng.random() < min(0.88, max(0.05, elapsed_frac * profile["completion_speed"] * 0.78))

            is_overdue_candidate = rng.random() < profile["overdue_rate"]
            is_blocked_candidate = rng.random() < profile["blocked_rate"]

            cursor_dt = in_prog_dt
            if cursor_dt < horizon_end:
                events.append((cursor_dt, "IN_PROGRESS"))
                if is_blocked_candidate:
                    blk_dt = cursor_dt + timedelta(days=int(rng.integers(1, 4)))
                    if blk_dt < horizon_end:
                        events.append((blk_dt, "BLOCKED"))
                        blk_len = int(rng.integers(4, 14))
                        if profile["recovery_midpoint"] and blk_dt >= midpoint_dt:
                            blk_len = min(blk_len, 4)
                        unblk_dt = blk_dt + timedelta(days=blk_len)
                        cursor_dt = unblk_dt
                        if unblk_dt < horizon_end and (not is_completed or task_finishes or rng.random() < 0.5):
                            events.append((unblk_dt, "IN_PROGRESS"))

                if rng.random() < profile["reopen_prob"] and cursor_dt + timedelta(days=3) < horizon_end:
                    rev_dt = cursor_dt + timedelta(days=int(rng.integers(2, 6)))
                    reopen_dt = rev_dt + timedelta(days=1)
                    if reopen_dt < horizon_end:
                        reopened_count = 1
                        events.append((rev_dt, "IN_REVIEW"))
                        events.append((reopen_dt, "REOPENED"))
                        cursor_dt = reopen_dt + timedelta(days=1)
                        if cursor_dt < horizon_end:
                            events.append((cursor_dt, "IN_PROGRESS"))

            completed_at: datetime | None = None
            if task_finishes:
                work_days = int(rng.integers(3, 11))
                if is_overdue_candidate:
                    target_done = max(cursor_dt + timedelta(days=3), due_date + timedelta(days=int(rng.integers(3, 18))))
                elif will_delay:
                    target_done = max(cursor_dt + timedelta(days=work_days), due_date + timedelta(days=int(rng.integers(0, 8))))
                else:
                    target_done = min(due_date, cursor_dt + timedelta(days=work_days))
                if profile["recovery_midpoint"] and target_done > midpoint_dt:
                    target_done = min(target_done, midpoint_dt + timedelta(days=max(2, (target_done - midpoint_dt).days // 2)))
                if target_done <= horizon_end:
                    completed_at = target_done
                    if completed_at > events[-1][0]:
                        events.append((completed_at, "DONE"))
                    else:
                        completed_at = events[-1][0] + timedelta(hours=4)
                        if completed_at <= horizon_end:
                            events.append((completed_at, "DONE"))
                        else:
                            completed_at = None

            final_status = events[-1][1]
            task_events_map[t_id] = events

            for e_i, (ev_ts, to_st) in enumerate(events):
                from_st = events[e_i - 1][1] if e_i > 0 else None
                status_history_rows.append(
                    {
                        "history_id": f"SYN-HIS-{hist_seq:07d}",
                        "organization_id": org_id,
                        "project_id": project_id,
                        "task_id": t_id,
                        "from_status": from_st,
                        "to_status": to_st,
                        "changed_at": _iso(ev_ts),
                        "data_origin": "synthetic",
                        "is_synthetic": True,
                    }
                )
                hist_seq += 1

            t_row = {
                "task_id": t_id,
                "organization_id": org_id,
                "project_id": project_id,
                "sprint_id": sprint_id,
                "assignee_resource_id": assignee_id,
                "title": f"{task_type.title()} #{t_i + 1} for {project_type}",
                "task_type": task_type,
                "priority": priority,
                "story_points": story_points,
                "is_scope_change": is_scope_change,
                "created_at": _iso(created_at),
                "due_date": _iso(due_date),
                "completed_at": _iso(completed_at),
                "reopened_count": reopened_count,
                "reassignment_count": reassigned_count,
                "final_status": final_status,
                "data_origin": "synthetic",
                "is_synthetic": True,
                "_created_dt": created_at,
                "_due_dt": due_date,
                "_completed_dt": completed_at,
            }
            project_tasks.append(t_row)
            tasks_rows.append({k: v for k, v in t_row.items() if not k.startswith("_")})

        # Generate causally valid, acyclic task dependencies within the same project
        n_deps = max(1, int(round(n_tasks * (0.35 if scenario == "blocked_dependencies" else 0.14))))
        project_deps: list[dict[str, Any]] = []
        used_pairs: set[tuple[str, str]] = set()
        ordered_indices = sorted(
            range(n_tasks),
            key=lambda pos: (
                project_tasks[pos]["_completed_dt"] or datetime.max,
                project_tasks[pos]["_created_dt"],
                pos,
            ),
        )
        for _ in range(n_deps * 8):
            if len(project_deps) >= n_deps or n_tasks < 2:
                break
            pos_u = int(rng.integers(0, n_tasks - 1))
            pos_v = int(rng.integers(pos_u + 1, n_tasks))
            blk_task = project_tasks[ordered_indices[pos_u]]
            dep_task = project_tasks[ordered_indices[pos_v]]
            pair_key = (blk_task["task_id"], dep_task["task_id"])
            if pair_key in used_pairs:
                continue
            dep_created = max(blk_task["_created_dt"], dep_task["_created_dt"])
            dep_resolved = blk_task["_completed_dt"]
            dep_done = dep_task["_completed_dt"]
            # Enforce causal validity: blocking task cannot resolve before dependency existed,
            # and blocked task cannot complete before blocking task resolves.
            if dep_resolved is not None and dep_resolved < dep_created:
                continue
            if dep_done is not None and (dep_resolved is None or dep_done < dep_resolved):
                continue
            used_pairs.add(pair_key)
            dep_row = {
                "dependency_id": f"SYN-DEP-{dep_seq:06d}",
                "organization_id": org_id,
                "project_id": project_id,
                "blocking_task_id": blk_task["task_id"],
                "blocked_task_id": dep_task["task_id"],
                "created_at": _iso(dep_created),
                "resolved_at": _iso(dep_resolved),
                "data_origin": "synthetic",
                "is_synthetic": True,
                "_created_dt": dep_created,
                "_resolved_dt": dep_resolved,
            }
            project_deps.append(dep_row)
            dependencies_rows.append({k: v for k, v in dep_row.items() if not k.startswith("_")})
            dep_seq += 1

        # Build point-in-time historical snapshots strictly using events <= snapshot_ts
        n_snaps = int(rng.integers(cfg.min_snapshots_per_project, cfg.max_snapshots_per_project + 1))
        obs_start = planned_start + timedelta(days=5)
        obs_end = min(horizon_end, baseline_deadline + timedelta(days=21))
        if obs_end <= obs_start:
            obs_end = obs_start + timedelta(days=n_snaps)
        snap_offsets = np.linspace(0, max(n_snaps, (obs_end - obs_start).days), n_snaps, dtype=int)
        seen_snap_days: set[int] = set()
        for off_day in snap_offsets:
            d_int = int(off_day)
            if d_int in seen_snap_days:
                d_int = max(seen_snap_days) + 1
            seen_snap_days.add(d_int)
            snap_ts = obs_start + timedelta(days=d_int)
            if snap_ts > horizon_end:
                snap_ts = horizon_end

            snap_row = _compute_project_snapshot_row(
                snapshot_id=f"SYN-SNP-{snapshot_seq:07d}",
                org_id=org_id,
                project_id=project_id,
                release_id=release_id,
                snap_ts=snap_ts,
                planned_start=planned_start,
                baseline_deadline=baseline_deadline,
                baseline_duration_days=baseline_duration_days,
                prev_slip_rate=prev_slip_rate,
                base_weekly_capacity=base_weekly_capacity,
                n_resources=n_resources,
                project_resource_ids=project_resource_ids,
                project_tasks=project_tasks,
                task_events_map=task_events_map,
                project_deps=project_deps,
                project_sprints=project_sprints,
                reassignment_timestamps=reassignment_timestamps,
                is_completed=is_completed,
                release_delayed=release_delayed,
            )
            if snap_row is not None:
                snapshots_rows.append(snap_row)
                snapshot_seq += 1

        actual_cost = round(
            planned_budget * profile["budget_burn_multiplier"] * (1.0 if is_completed else 0.65),
            2,
        )
        projects_rows.append(
            {
                "project_id": project_id,
                "organization_id": org_id,
                "project_name": f"{project_type.replace('_', ' ').title()} Initiative {idx:04d}",
                "project_type": project_type,
                "methodology": methodology,
                "scenario_tag": scenario,
                "planned_start_date": _iso(planned_start),
                "planned_end_date": _iso(baseline_deadline),
                "actual_end_date": _iso(actual_end),
                "planned_budget": planned_budget,
                "actual_cost_to_date": actual_cost,
                "previous_release_slip_rate": prev_slip_rate,
                "is_completed": is_completed,
                "status": "COMPLETED" if is_completed else "IN_PROGRESS",
                "data_origin": "synthetic",
                "is_synthetic": True,
            }
        )
        releases_rows.append(
            {
                "release_id": release_id,
                "organization_id": org_id,
                "project_id": project_id,
                "version_name": f"v1.{idx % 10}.0",
                "baseline_deadline": _iso(baseline_deadline),
                "actual_release_date": _iso(actual_end),
                "tolerance_days": cfg.tolerance_days,
                "is_completed": is_completed,
                "release_delayed": release_delayed,
                "data_origin": "synthetic",
                "is_synthetic": True,
            }
        )

    tables: dict[str, pd.DataFrame] = {
        "projects": pd.DataFrame(projects_rows),
        "releases": pd.DataFrame(releases_rows),
        "sprints": pd.DataFrame(sprints_rows),
        "resources": pd.DataFrame(resources_rows),
        "tasks": pd.DataFrame(tasks_rows),
        "task_dependencies": pd.DataFrame(dependencies_rows),
        "task_status_history": pd.DataFrame(status_history_rows),
        "project_snapshots": pd.DataFrame(snapshots_rows),
    }

    # Nullable integer dtype for release_delayed so ongoing projects remain pd.NA (never 0/1!)
    tables["releases"]["release_delayed"] = tables["releases"]["release_delayed"].astype("Int64")
    tables["project_snapshots"]["release_delayed"] = tables["project_snapshots"]["release_delayed"].astype("Int64")

    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_origin": "synthetic",
        "is_synthetic": True,
        "disclaimer": (
            "All records in this directory are synthetically generated for schema validation, "
            "feature-pipeline verification, and baseline engineering tests. Synthetic-data metrics "
            "must NOT be presented as proof of real-world predictive accuracy."
        ),
        "config": asdict(cfg),
        "counts": {name: int(len(df)) for name, df in tables.items()},
        "completed_projects": int(tables["projects"]["is_completed"].sum()),
        "incomplete_projects": int((~tables["projects"]["is_completed"]).sum()),
        "release_delayed_distribution": {
            str(k): int(v)
            for k, v in tables["releases"]["release_delayed"].value_counts(dropna=False).items()
        },
        "scenario_distribution": {
            str(k): int(v) for k, v in tables["projects"]["scenario_tag"].value_counts().items()
        },
        "project_type_distribution": {
            str(k): int(v) for k, v in tables["projects"]["project_type"].value_counts().items()
        },
    }

    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        for name, df in tables.items():
            df.to_csv(output_dir / f"{name}.csv", index=False)
            df.to_parquet(output_dir / f"{name}.parquet", index=False)
        (output_dir / "synthetic_generation_manifest.json").write_text(
            json.dumps(summary, indent=2),
            encoding="utf-8",
        )

    return {"tables": tables, "summary": summary}
