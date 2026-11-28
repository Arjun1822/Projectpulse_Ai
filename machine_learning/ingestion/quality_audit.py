"""Relational integrity, temporal consistency, and leakage audit for synthetic datasets."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import pandas as pd

from machine_learning.config import SYNTHETIC_DATA_DIR


def audit_synthetic_tables(tables: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """Validate relational integrity, temporal consistency, and target separation."""
    projects = tables["projects"]
    releases = tables["releases"]
    sprints = tables["sprints"]
    resources = tables["resources"]
    tasks = tables["tasks"]
    deps = tables["task_dependencies"]
    history = tables["task_status_history"]
    snapshots = tables["project_snapshots"]

    project_ids = set(projects["project_id"])
    sprint_proj_map = dict(zip(sprints["sprint_id"], sprints["project_id"]))
    resource_proj_map = dict(zip(resources["resource_id"], resources["project_id"]))
    task_proj_map = dict(zip(tasks["task_id"], tasks["project_id"]))

    # Chronological & label definition checks
    snap_ts_dt = pd.to_datetime(snapshots["snapshot_timestamp"])
    proj_start_map = dict(zip(projects["project_id"], pd.to_datetime(projects["planned_start_date"])))
    proj_actual_end_map = dict(zip(projects["project_id"], pd.to_datetime(projects["actual_end_date"])))
    snapshots_after_start = bool((snap_ts_dt >= snapshots["project_id"].map(proj_start_map)).all())
    completed_snaps = snapshots.loc[snapshots["is_completed_project"]]
    completed_snap_before_end = bool(
        (
            pd.to_datetime(completed_snaps["snapshot_timestamp"])
            <= completed_snaps["project_id"].map(proj_actual_end_map)
        ).all()
    )

    hist_dt = pd.to_datetime(history["changed_at"])
    task_created_map = dict(zip(tasks["task_id"], pd.to_datetime(tasks["created_at"])))
    hist_after_task_created = bool((hist_dt >= history["task_id"].map(task_created_map)).all())
    hist_monotonic = bool(
        history.assign(_dt=hist_dt).groupby("task_id")["_dt"].is_monotonic_increasing.all()
    )
    snap_monotonic = bool(
        snapshots.assign(_dt=snap_ts_dt).groupby("project_id")["_dt"].is_monotonic_increasing.all()
    )

    comp_rel = releases.loc[releases["is_completed"]].copy()
    expected_delayed = (
        pd.to_datetime(comp_rel["actual_release_date"])
        > (pd.to_datetime(comp_rel["baseline_deadline"]) + pd.to_timedelta(comp_rel["tolerance_days"], unit="D"))
    ).astype("Int64")
    release_label_exact = bool((comp_rel["release_delayed"].astype("Int64") == expected_delayed).all())

    # Dependency causality and task-history consistency checks
    if len(deps) > 0:
        dep_created_dt = pd.to_datetime(deps["created_at"])
        dep_resolved_dt = pd.to_datetime(deps["resolved_at"])
        resolved_mask = dep_resolved_dt.notna()
        deps_resolved_after_created = bool(
            (dep_resolved_dt.loc[resolved_mask] >= dep_created_dt.loc[resolved_mask]).all()
        )
        task_comp_map = dict(zip(tasks["task_id"], pd.to_datetime(tasks["completed_at"])))
        blk_done = deps["blocking_task_id"].map(task_comp_map)
        dep_done = deps["blocked_task_id"].map(task_comp_map)
        invalid_causal = (dep_done.notna() & blk_done.isna()) | (
            dep_done.notna() & blk_done.notna() & (dep_done < blk_done)
        )
        deps_blocked_not_completed_before_blocker = bool((~invalid_causal).all())
    else:
        deps_resolved_after_created = True
        deps_blocked_not_completed_before_blocker = True

    reopen_counts = history.loc[history["to_status"] == "REOPENED"].groupby("task_id").size()
    tasks_reopened_count_matches_history = bool(
        (tasks["reopened_count"] == tasks["task_id"].map(reopen_counts).fillna(0).astype(int)).all()
    )
    last_statuses = history.assign(_dt=hist_dt).sort_values(["task_id", "_dt"]).groupby("task_id")["to_status"].last()
    tasks_final_status_matches_history = bool((tasks["final_status"] == tasks["task_id"].map(last_statuses)).all())
    tasks_completed_at_matches_done = bool(
        ((tasks["final_status"] == "DONE") == tasks["completed_at"].notna()).all()
    )
    sprints_valid_dates_and_points = bool(
        (pd.to_datetime(sprints["end_date"]) >= pd.to_datetime(sprints["start_date"])).all()
        and (sprints["planned_points"] > 0).all()
        and (sprints["completed_points"] >= 0).all()
    )

    feature_cols = [
        "planned_progress",
        "actual_progress",
        "progress_deviation",
        "completion_rate",
        "overdue_task_count",
        "overdue_task_ratio",
        "blocked_task_count",
        "blocked_task_ratio",
        "critical_open_tasks",
        "average_task_age",
        "scope_change_count",
        "team_capacity_ratio",
        "assignee_workload",
        "reassignment_count",
        "dependency_block_count",
        "days_remaining",
        "schedule_variance",
        "previous_release_slip_rate",
        "sprint_completion_rate",
        "task_reopen_rate",
        "defect_density",
    ]
    no_missing_snapshot_features = bool(snapshots[feature_cols].notna().all().all())

    checks: dict[str, Any] = {
        "audited_at_utc": datetime.now(timezone.utc).isoformat(),
        "counts": {k: int(len(v)) for k, v in tables.items()},
        "thresholds_met": {
            "projects_ge_1000": len(projects) >= 1000,
            "snapshots_ge_10000": len(snapshots) >= 10000,
            "tasks_ge_30000": len(tasks) >= 30000,
            "resources_ge_5000": len(resources) >= 5000,
        },
        "relational_integrity": {
            "releases_valid_projects": bool(set(releases["project_id"]).issubset(project_ids)),
            "sprints_valid_projects": bool(set(sprints["project_id"]).issubset(project_ids)),
            "resources_valid_projects": bool(set(resources["project_id"]).issubset(project_ids)),
            "tasks_valid_projects": bool(set(tasks["project_id"]).issubset(project_ids)),
            "tasks_same_project_sprint": bool(
                (tasks["sprint_id"].map(sprint_proj_map) == tasks["project_id"]).all()
            ),
            "tasks_same_project_resource": bool(
                (tasks["assignee_resource_id"].map(resource_proj_map) == tasks["project_id"]).all()
            ),
            "deps_no_self_loops": bool((deps["blocking_task_id"] != deps["blocked_task_id"]).all())
            if len(deps) > 0
            else True,
            "deps_same_project": bool(
                (
                    (deps["blocking_task_id"].map(task_proj_map) == deps["project_id"])
                    & (deps["blocked_task_id"].map(task_proj_map) == deps["project_id"])
                ).all()
            )
            if len(deps) > 0
            else True,
            "snapshots_valid_projects": bool(set(snapshots["project_id"]).issubset(project_ids)),
        },
        "temporal_consistency": {
            "task_due_after_created": bool(
                (pd.to_datetime(tasks["due_date"]) >= pd.to_datetime(tasks["created_at"])).all()
            ),
            "completed_after_created": bool(
                (
                    pd.to_datetime(tasks.loc[tasks["completed_at"].notna(), "completed_at"])
                    >= pd.to_datetime(tasks.loc[tasks["completed_at"].notna(), "created_at"])
                ).all()
            ),
            "history_after_task_created": hist_after_task_created,
            "history_monotonic_per_task": hist_monotonic,
            "deps_resolved_after_created": deps_resolved_after_created,
            "deps_blocked_not_completed_before_blocker": deps_blocked_not_completed_before_blocker,
            "tasks_reopened_count_matches_history": tasks_reopened_count_matches_history,
            "tasks_final_status_matches_history": tasks_final_status_matches_history,
            "tasks_completed_at_matches_done": tasks_completed_at_matches_done,
            "sprints_valid_dates_and_points": sprints_valid_dates_and_points,
            "snapshots_after_project_start": snapshots_after_start,
            "completed_snapshots_before_actual_end": completed_snap_before_end,
            "snapshots_monotonic_per_project": snap_monotonic,
            "no_missing_snapshot_features": no_missing_snapshot_features,
            "incomplete_projects_unlabeled": bool(
                releases.loc[~releases["is_completed"], "release_delayed"].isna().all()
                and snapshots.loc[~snapshots["is_completed_project"], "release_delayed"].isna().all()
            ),
            "completed_projects_labeled": bool(
                releases.loc[releases["is_completed"], "release_delayed"].notna().all()
                and snapshots.loc[snapshots["is_completed_project"], "release_delayed"].notna().all()
            ),
            "release_delay_label_matches_deadline": release_label_exact,
        },
        "data_origin_labeling": {
            name: bool((df["data_origin"] == "synthetic").all() and df["is_synthetic"].all())
            for name, df in tables.items()
        },
        "duplicate_primary_keys": {
            "projects": int(projects["project_id"].duplicated().sum()),
            "releases": int(releases["release_id"].duplicated().sum()),
            "sprints": int(sprints["sprint_id"].duplicated().sum()),
            "resources": int(resources["resource_id"].duplicated().sum()),
            "tasks": int(tasks["task_id"].duplicated().sum()),
            "task_dependencies": int(deps["dependency_id"].duplicated().sum()),
            "task_status_history": int(history["history_id"].duplicated().sum()),
            "project_snapshots": int(snapshots["snapshot_id"].duplicated().sum()),
        },
    }

    all_relational = all(checks["relational_integrity"].values())
    all_temporal = all(checks["temporal_consistency"].values())
    all_labeled = all(checks["data_origin_labeling"].values())
    no_dups = all(v == 0 for v in checks["duplicate_primary_keys"].values())
    checks["overall_passed"] = bool(all_relational and all_temporal and all_labeled and no_dups)
    return checks


def run_audit_from_disk(synthetic_dir: Path = SYNTHETIC_DATA_DIR) -> dict[str, Any]:
    """Load generated synthetic Parquet tables and write quality_audit_report.json."""
    table_names = (
        "projects",
        "releases",
        "sprints",
        "resources",
        "tasks",
        "task_dependencies",
        "task_status_history",
        "project_snapshots",
    )
    tables = {name: pd.read_parquet(synthetic_dir / f"{name}.parquet") for name in table_names}
    report = audit_synthetic_tables(tables)
    (synthetic_dir / "quality_audit_report.json").write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )
    return report


if __name__ == "__main__":
    res = run_audit_from_disk()
    print(json.dumps(res, indent=2))
