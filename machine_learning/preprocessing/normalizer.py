"""Categorical value normalization preserving original raw audit columns."""

from __future__ import annotations

from typing import Any

import pandas as pd

STATUS_MAP: dict[str, str] = {
    "todo": "TODO",
    "to do": "TODO",
    "backlog": "TODO",
    "open": "TODO",
    "new": "TODO",
    "selected for development": "TODO",
    "in progress": "IN_PROGRESS",
    "in_progress": "IN_PROGRESS",
    "active": "IN_PROGRESS",
    "in review": "IN_REVIEW",
    "in_review": "IN_REVIEW",
    "code review": "IN_REVIEW",
    "qa": "IN_REVIEW",
    "testing": "IN_REVIEW",
    "blocked": "BLOCKED",
    "impeded": "BLOCKED",
    "reopened": "REOPENED",
    "done": "DONE",
    "closed": "DONE",
    "resolved": "DONE",
    "completed": "DONE",
    "complete": "DONE",
}

PRIORITY_MAP: dict[str, str] = {
    "p1": "CRITICAL",
    "critical": "CRITICAL",
    "blocker": "CRITICAL",
    "highest": "CRITICAL",
    "p2": "HIGH",
    "high": "HIGH",
    "major": "HIGH",
    "p3": "MEDIUM",
    "medium": "MEDIUM",
    "normal": "MEDIUM",
    "p4": "LOW",
    "low": "LOW",
    "minor": "LOW",
    "trivial": "LOW",
    "lowest": "LOW",
}

ISSUE_TYPE_MAP: dict[str, str] = {
    "story": "story",
    "user story": "story",
    "bug": "bug",
    "defect": "bug",
    "task": "task",
    "sub-task": "task",
    "subtask": "task",
    "epic": "epic",
    "feature": "feature",
    "new feature": "feature",
    "improvement": "improvement",
}

PROJECT_TYPE_MAP: dict[str, str] = {
    "agile": "agile_software",
    "agile_software": "agile_software",
    "agile software": "agile_software",
    "web": "web_app",
    "web_app": "web_app",
    "web application": "web_app",
    "mobile": "mobile_app",
    "mobile_app": "mobile_app",
    "mobile application": "mobile_app",
    "api": "api_service",
    "api_service": "api_service",
    "api development": "api_service",
    "enterprise": "enterprise_software",
    "enterprise_software": "enterprise_software",
    "enterprise software": "enterprise_software",
    "maintenance": "maintenance",
}

METHODOLOGY_MAP: dict[str, str] = {
    "agile": "agile_scrum",
    "scrum": "agile_scrum",
    "agile_scrum": "agile_scrum",
    "agile scrum": "agile_scrum",
    "kanban": "kanban",
    "waterfall": "waterfall",
    "hybrid": "hybrid",
}

CATEGORY_MAPPINGS: dict[str, dict[str, str]] = {
    "status": STATUS_MAP,
    "priority": PRIORITY_MAP,
    "issue_type": ISSUE_TYPE_MAP,
    "project_type": PROJECT_TYPE_MAP,
    "methodology": METHODOLOGY_MAP,
}


def normalize_categorical_columns(
    df: pd.DataFrame,
    column_to_kind: dict[str, str],
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Normalize specified categorical columns and preserve <col>_raw audit columns."""
    out = df.copy()
    stats: dict[str, Any] = {}

    for col, kind in column_to_kind.items():
        if col not in out.columns:
            continue
        mapping = CATEGORY_MAPPINGS[kind]
        raw_series = out[col].copy()
        audit_col = f"{col}_raw"
        if audit_col not in out.columns:
            out[audit_col] = raw_series

        normalized_vals: list[Any] = []
        changed_count = 0
        unmapped_values: set[str] = set()

        for val in raw_series:
            if pd.isna(val):
                normalized_vals.append(pd.NA)
                continue
            raw_str = str(val).strip()
            lookup = raw_str.lower().replace("-", " ").replace("_", " ")
            lookup_collapsed = " ".join(lookup.split())
            mapped = mapping.get(raw_str.lower()) or mapping.get(lookup_collapsed)
            if mapped is None:
                unmapped_values.add(raw_str)
                mapped = raw_str
            if mapped != raw_str:
                changed_count += 1
            normalized_vals.append(mapped)

        out[col] = pd.Series(normalized_vals, index=out.index, dtype="object")
        stats[col] = {
            "category_kind": kind,
            "values_transformed": changed_count,
            "unmapped_values": sorted(unmapped_values),
            "unique_after": int(out[col].dropna().nunique()),
        }

    return out, stats
