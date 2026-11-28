"""Schema validation contracts and diagnostics for public and synthetic datasets."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd


@dataclass(frozen=True)
class ColumnRule:
    """Validation rule for an individual dataset column."""

    name: str
    dtype_family: str  # "string", "int", "float", "numeric", "bool", "datetime"
    nullable: bool = True
    min_value: float | None = None
    max_value: float | None = None


@dataclass(frozen=True)
class DatasetSchemaSpec:
    """Schema contract for validating tabular input datasets."""

    dataset_name: str
    required_columns: tuple[str, ...]
    column_rules: tuple[ColumnRule, ...] = field(default_factory=tuple)
    primary_key: str | None = None


def _matches_dtype_family(series: pd.Series, dtype_family: str) -> bool:
    if dtype_family == "string":
        return pd.api.types.is_string_dtype(series) or pd.api.types.is_object_dtype(series) or pd.api.types.is_categorical_dtype(series)
    if dtype_family == "int":
        return pd.api.types.is_integer_dtype(series)
    if dtype_family == "float":
        return pd.api.types.is_float_dtype(series) or pd.api.types.is_integer_dtype(series)
    if dtype_family == "numeric":
        return pd.api.types.is_numeric_dtype(series)
    if dtype_family == "bool":
        return pd.api.types.is_bool_dtype(series)
    if dtype_family == "datetime":
        if pd.api.types.is_datetime64_any_dtype(series):
            return True
        if pd.api.types.is_string_dtype(series) or pd.api.types.is_object_dtype(series):
            non_null = series.dropna()
            if len(non_null) == 0:
                return True
            parsed = pd.to_datetime(non_null.head(50), errors="coerce", format="mixed")
            return bool(parsed.notna().mean() >= 0.8)
        return False
    raise ValueError(f"Unknown dtype_family: {dtype_family}")


def validate_dataframe_schema(df: pd.DataFrame, spec: DatasetSchemaSpec) -> dict[str, Any]:
    """Validate DataFrame columns, dtypes, nullability, and numeric bounds without dropping rows."""
    cols = set(str(c) for c in df.columns)
    required_set = set(spec.required_columns)
    missing_columns = sorted(required_set - cols)
    extra_columns = sorted(cols - required_set)

    dtype_mismatches: dict[str, dict[str, str]] = {}
    unexpected_null_columns: dict[str, int] = {}
    range_violations: dict[str, dict[str, int | float]] = {}

    for rule in spec.column_rules:
        if rule.name not in cols:
            continue
        series = df[rule.name]
        if not _matches_dtype_family(series, rule.dtype_family):
            dtype_mismatches[rule.name] = {
                "expected": rule.dtype_family,
                "actual": str(series.dtype),
            }
        null_count = int(series.isna().sum())
        if not rule.nullable and null_count > 0:
            unexpected_null_columns[rule.name] = null_count
        if (rule.min_value is not None or rule.max_value is not None) and pd.api.types.is_numeric_dtype(series):
            non_null = series.dropna()
            below = int((non_null < rule.min_value).sum()) if rule.min_value is not None else 0
            above = int((non_null > rule.max_value).sum()) if rule.max_value is not None else 0
            if below > 0 or above > 0:
                range_violations[rule.name] = {
                    "below_min": below,
                    "above_max": above,
                }

    valid = (
        len(missing_columns) == 0
        and len(dtype_mismatches) == 0
        and len(unexpected_null_columns) == 0
        and len(range_violations) == 0
    )
    return {
        "dataset_name": spec.dataset_name,
        "valid": valid,
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "missing_columns": missing_columns,
        "extra_columns": extra_columns,
        "dtype_mismatches": dtype_mismatches,
        "unexpected_null_columns": unexpected_null_columns,
        "range_violations": range_violations,
    }


SYNTHETIC_SCHEMA_SPECS: dict[str, DatasetSchemaSpec] = {
    "projects": DatasetSchemaSpec(
        dataset_name="synthetic_projects",
        primary_key="project_id",
        required_columns=(
            "project_id",
            "organization_id",
            "project_name",
            "project_type",
            "methodology",
            "scenario_tag",
            "planned_start_date",
            "planned_end_date",
            "actual_end_date",
            "planned_budget",
            "actual_cost_to_date",
            "previous_release_slip_rate",
            "is_completed",
            "status",
            "data_origin",
            "is_synthetic",
        ),
        column_rules=(
            ColumnRule("project_id", "string", nullable=False),
            ColumnRule("organization_id", "string", nullable=False),
            ColumnRule("project_type", "string", nullable=False),
            ColumnRule("methodology", "string", nullable=False),
            ColumnRule("planned_start_date", "datetime", nullable=False),
            ColumnRule("planned_end_date", "datetime", nullable=False),
            ColumnRule("actual_end_date", "datetime", nullable=True),
            ColumnRule("planned_budget", "numeric", nullable=False, min_value=0.0),
            ColumnRule("actual_cost_to_date", "numeric", nullable=False, min_value=0.0),
            ColumnRule("previous_release_slip_rate", "numeric", nullable=False, min_value=0.0, max_value=1.0),
            ColumnRule("is_completed", "bool", nullable=False),
            ColumnRule("is_synthetic", "bool", nullable=False),
        ),
    ),
    "releases": DatasetSchemaSpec(
        dataset_name="synthetic_releases",
        primary_key="release_id",
        required_columns=(
            "release_id",
            "organization_id",
            "project_id",
            "version_name",
            "baseline_deadline",
            "actual_release_date",
            "tolerance_days",
            "is_completed",
            "release_delayed",
            "data_origin",
            "is_synthetic",
        ),
        column_rules=(
            ColumnRule("release_id", "string", nullable=False),
            ColumnRule("project_id", "string", nullable=False),
            ColumnRule("baseline_deadline", "datetime", nullable=False),
            ColumnRule("actual_release_date", "datetime", nullable=True),
            ColumnRule("tolerance_days", "int", nullable=False, min_value=0),
            ColumnRule("is_completed", "bool", nullable=False),
            ColumnRule("release_delayed", "numeric", nullable=True, min_value=0, max_value=1),
        ),
    ),
    "sprints": DatasetSchemaSpec(
        dataset_name="synthetic_sprints",
        primary_key="sprint_id",
        required_columns=(
            "sprint_id",
            "organization_id",
            "project_id",
            "sprint_number",
            "start_date",
            "end_date",
            "planned_points",
            "completed_points",
            "status",
            "data_origin",
            "is_synthetic",
        ),
        column_rules=(
            ColumnRule("sprint_id", "string", nullable=False),
            ColumnRule("project_id", "string", nullable=False),
            ColumnRule("sprint_number", "int", nullable=False, min_value=1),
            ColumnRule("start_date", "datetime", nullable=False),
            ColumnRule("end_date", "datetime", nullable=False),
            ColumnRule("planned_points", "int", nullable=False, min_value=1),
            ColumnRule("completed_points", "int", nullable=False, min_value=0),
        ),
    ),
    "resources": DatasetSchemaSpec(
        dataset_name="synthetic_resources",
        primary_key="resource_id",
        required_columns=(
            "resource_id",
            "organization_id",
            "project_id",
            "member_code",
            "role",
            "weekly_capacity_hours",
            "allocated_hours",
            "effective_from",
            "effective_to",
            "data_origin",
            "is_synthetic",
        ),
        column_rules=(
            ColumnRule("resource_id", "string", nullable=False),
            ColumnRule("project_id", "string", nullable=False),
            ColumnRule("weekly_capacity_hours", "numeric", nullable=False, min_value=1.0),
            ColumnRule("allocated_hours", "numeric", nullable=False, min_value=0.0),
            ColumnRule("effective_from", "datetime", nullable=False),
            ColumnRule("effective_to", "datetime", nullable=True),
        ),
    ),
    "tasks": DatasetSchemaSpec(
        dataset_name="synthetic_tasks",
        primary_key="task_id",
        required_columns=(
            "task_id",
            "organization_id",
            "project_id",
            "sprint_id",
            "assignee_resource_id",
            "title",
            "task_type",
            "priority",
            "story_points",
            "is_scope_change",
            "created_at",
            "due_date",
            "completed_at",
            "reopened_count",
            "reassignment_count",
            "final_status",
            "data_origin",
            "is_synthetic",
        ),
        column_rules=(
            ColumnRule("task_id", "string", nullable=False),
            ColumnRule("project_id", "string", nullable=False),
            ColumnRule("task_type", "string", nullable=False),
            ColumnRule("priority", "string", nullable=False),
            ColumnRule("story_points", "int", nullable=False, min_value=1),
            ColumnRule("created_at", "datetime", nullable=False),
            ColumnRule("due_date", "datetime", nullable=False),
            ColumnRule("completed_at", "datetime", nullable=True),
            ColumnRule("reopened_count", "int", nullable=False, min_value=0),
            ColumnRule("reassignment_count", "int", nullable=False, min_value=0),
            ColumnRule("final_status", "string", nullable=False),
        ),
    ),
    "task_dependencies": DatasetSchemaSpec(
        dataset_name="synthetic_task_dependencies",
        primary_key="dependency_id",
        required_columns=(
            "dependency_id",
            "organization_id",
            "project_id",
            "blocking_task_id",
            "blocked_task_id",
            "created_at",
            "resolved_at",
            "data_origin",
            "is_synthetic",
        ),
        column_rules=(
            ColumnRule("dependency_id", "string", nullable=False),
            ColumnRule("blocking_task_id", "string", nullable=False),
            ColumnRule("blocked_task_id", "string", nullable=False),
            ColumnRule("created_at", "datetime", nullable=False),
            ColumnRule("resolved_at", "datetime", nullable=True),
        ),
    ),
    "task_status_history": DatasetSchemaSpec(
        dataset_name="synthetic_task_status_history",
        primary_key="history_id",
        required_columns=(
            "history_id",
            "organization_id",
            "project_id",
            "task_id",
            "from_status",
            "to_status",
            "changed_at",
            "data_origin",
            "is_synthetic",
        ),
        column_rules=(
            ColumnRule("history_id", "string", nullable=False),
            ColumnRule("task_id", "string", nullable=False),
            ColumnRule("to_status", "string", nullable=False),
            ColumnRule("changed_at", "datetime", nullable=False),
        ),
    ),
    "project_snapshots": DatasetSchemaSpec(
        dataset_name="synthetic_project_snapshots",
        primary_key="snapshot_id",
        required_columns=(
            "snapshot_id",
            "organization_id",
            "project_id",
            "release_id",
            "snapshot_timestamp",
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
            "is_completed_project",
            "release_delayed",
            "data_origin",
            "is_synthetic",
        ),
        column_rules=(
            ColumnRule("snapshot_id", "string", nullable=False),
            ColumnRule("project_id", "string", nullable=False),
            ColumnRule("snapshot_timestamp", "datetime", nullable=False),
            ColumnRule("planned_progress", "numeric", nullable=False, min_value=0.0, max_value=100.0),
            ColumnRule("actual_progress", "numeric", nullable=False, min_value=0.0, max_value=100.0),
            ColumnRule("completion_rate", "numeric", nullable=False, min_value=0.0, max_value=1.0),
            ColumnRule("overdue_task_ratio", "numeric", nullable=False, min_value=0.0, max_value=1.0),
            ColumnRule("blocked_task_ratio", "numeric", nullable=False, min_value=0.0, max_value=1.0),
            ColumnRule("release_delayed", "numeric", nullable=True, min_value=0, max_value=1),
        ),
    ),
}

PUBLIC_SCHEMA_SPECS: dict[str, DatasetSchemaSpec] = {
    "jira_release_slip": DatasetSchemaSpec(
        dataset_name="jira_release_slip",
        required_columns=(
            "release_id",
            "collection",
            "project",
            "release_name",
            "release_date",
            "k",
            "issue_key",
            "priority",
            "bug",
            "feature",
            "slipped",
            "outcome",
            "split",
        ),
        column_rules=(
            ColumnRule("release_id", "string", nullable=False),
            ColumnRule("collection", "string", nullable=False),
            ColumnRule("project", "string", nullable=False),
            ColumnRule("release_date", "datetime", nullable=False),
            ColumnRule("k", "int", nullable=False, min_value=1),
            ColumnRule("issue_key", "string", nullable=False),
            ColumnRule("slipped", "numeric", nullable=False, min_value=0, max_value=1),
        ),
    ),
    "jira_release_readiness": DatasetSchemaSpec(
        dataset_name="jira_release_readiness",
        required_columns=(
            "release_id",
            "collection",
            "project",
            "release_name",
            "release_date",
            "k",
            "scheduled",
            "release_open",
            "slipped",
            "slip_rate",
            "mostly_slipped",
            "split",
        ),
        column_rules=(
            ColumnRule("release_id", "string", nullable=False),
            ColumnRule("release_date", "datetime", nullable=False),
            ColumnRule("k", "int", nullable=False, min_value=1),
            ColumnRule("slip_rate", "numeric", nullable=False, min_value=0.0, max_value=1.0),
            ColumnRule("mostly_slipped", "numeric", nullable=False, min_value=0, max_value=1),
        ),
    ),
    "jira_sprint_delivery": DatasetSchemaSpec(
        dataset_name="jira_sprint_delivery",
        required_columns=(
            "collection",
            "sprint_id",
            "board_id",
            "sprint_start",
            "sprint_end",
            "sprint_complete",
            "sprint_committed",
            "sprint_points",
            "sprint_length_days",
            "done_share",
            "carried_over_share",
            "split",
        ),
        column_rules=(
            ColumnRule("collection", "string", nullable=False),
            ColumnRule("sprint_start", "datetime", nullable=False),
            ColumnRule("sprint_end", "datetime", nullable=False),
            ColumnRule("sprint_complete", "datetime", nullable=False),
            ColumnRule("done_share", "numeric", nullable=False, min_value=0.0, max_value=1.0),
        ),
    ),
    "kaggle_agile_issues": DatasetSchemaSpec(
        dataset_name="kaggle_agile_issues",
        primary_key="issue_id",
        required_columns=(
            "issue_id",
            "issue_key",
            "project_id",
            "team_id",
            "epic_id",
            "assignee_id",
            "issue_type",
            "priority",
            "summary",
            "created_at",
            "resolved_at",
            "story_points",
            "current_status",
            "sprint_id",
        ),
        column_rules=(
            ColumnRule("issue_id", "int", nullable=False),
            ColumnRule("issue_key", "string", nullable=False),
            ColumnRule("issue_type", "string", nullable=False),
            ColumnRule("priority", "string", nullable=False),
            ColumnRule("created_at", "datetime", nullable=False),
            ColumnRule("resolved_at", "datetime", nullable=True),
            ColumnRule("story_points", "numeric", nullable=False, min_value=0),
            ColumnRule("current_status", "string", nullable=False),
        ),
    ),
    "kaggle_agile_issue_status_history": DatasetSchemaSpec(
        dataset_name="kaggle_agile_issue_status_history",
        required_columns=("issue_id", "status", "changed_at"),
        column_rules=(
            ColumnRule("issue_id", "int", nullable=False),
            ColumnRule("status", "string", nullable=False),
            ColumnRule("changed_at", "datetime", nullable=False),
        ),
    ),
    "kaggle_agile_sprints": DatasetSchemaSpec(
        dataset_name="kaggle_agile_sprints",
        primary_key="sprint_id",
        required_columns=("sprint_id", "project_id", "sprint_name", "start_date", "end_date"),
        column_rules=(
            ColumnRule("sprint_id", "int", nullable=False),
            ColumnRule("start_date", "datetime", nullable=False),
            ColumnRule("end_date", "datetime", nullable=False),
        ),
    ),
    "kaggle_agile_releases": DatasetSchemaSpec(
        dataset_name="kaggle_agile_releases",
        primary_key="release_id",
        required_columns=("release_id", "project_id", "release_name", "release_date"),
        column_rules=(
            ColumnRule("release_id", "int", nullable=False),
            ColumnRule("release_date", "datetime", nullable=False),
        ),
    ),
    "kaggle_agile_projects": DatasetSchemaSpec(
        dataset_name="kaggle_agile_projects",
        primary_key="project_id",
        required_columns=("project_id", "project_key", "project_name", "owner_team_id"),
        column_rules=(
            ColumnRule("project_id", "int", nullable=False),
            ColumnRule("project_key", "string", nullable=False),
        ),
    ),
    "kaggle_agile_epics": DatasetSchemaSpec(
        dataset_name="kaggle_agile_epics",
        primary_key="epic_id",
        required_columns=("epic_id", "project_id", "team_id", "epic_key", "epic_name"),
        column_rules=(
            ColumnRule("epic_id", "int", nullable=False),
            ColumnRule("epic_key", "string", nullable=False),
        ),
    ),
    "kaggle_agile_release_issues": DatasetSchemaSpec(
        dataset_name="kaggle_agile_release_issues",
        required_columns=("release_id", "issue_id"),
        column_rules=(
            ColumnRule("release_id", "int", nullable=False),
            ColumnRule("issue_id", "int", nullable=False),
        ),
    ),
    "kaggle_agile_teams": DatasetSchemaSpec(
        dataset_name="kaggle_agile_teams",
        primary_key="team_id",
        required_columns=("team_id", "team_name", "specialization", "team_type"),
        column_rules=(
            ColumnRule("team_id", "int", nullable=False),
            ColumnRule("team_name", "string", nullable=False),
        ),
    ),
    "kaggle_agile_team_members": DatasetSchemaSpec(
        dataset_name="kaggle_agile_team_members",
        primary_key="member_id",
        required_columns=("member_id", "team_id", "role", "seniority"),
        column_rules=(
            ColumnRule("member_id", "int", nullable=False),
            ColumnRule("team_id", "int", nullable=False),
        ),
    ),
}
