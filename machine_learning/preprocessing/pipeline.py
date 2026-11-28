"""Phase 3 data cleaning pipeline converting raw public & synthetic data to processed outputs."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import pandas as pd

from machine_learning.config import PROCESSED_DATA_DIR, PROJECT_ROOT, RAW_DATA_DIR, SYNTHETIC_DATA_DIR
from machine_learning.preprocessing.cleaner import CleaningConfig, CleaningResult, clean_table
from machine_learning.preprocessing.schema_validator import PUBLIC_SCHEMA_SPECS, SYNTHETIC_SCHEMA_SPECS


def _rel_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(PROJECT_ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


def _export_result(result: CleaningResult, target_dir: Path, stem: str) -> dict[str, Any]:
    target_dir.mkdir(parents=True, exist_ok=True)
    csv_path = target_dir / f"{stem}.csv"
    parquet_path = target_dir / f"{stem}.parquet"
    report_path = target_dir / f"{stem}_cleaning_report.json"

    result.cleaned_df.to_csv(csv_path, index=False)
    result.cleaned_df.to_parquet(parquet_path, index=False)

    removed_path = None
    if len(result.removed_duplicates_df) > 0:
        removed_csv = target_dir / f"{stem}_removed_duplicates.csv"
        result.removed_duplicates_df.to_csv(removed_csv, index=False)
        removed_path = _rel_path(removed_csv)

    report_payload = {
        **result.report,
        "outputs": {
            "csv": _rel_path(csv_path),
            "parquet": _rel_path(parquet_path),
            "removed_duplicates_csv": removed_path,
        },
    }
    report_path.write_text(json.dumps(report_payload, indent=2), encoding="utf-8")
    return report_payload


def run_phase3_cleaning_pipeline(
    raw_dir: Path = RAW_DATA_DIR,
    synthetic_dir: Path = SYNTHETIC_DATA_DIR,
    processed_dir: Path = PROCESSED_DATA_DIR,
) -> dict[str, Any]:
    """Run cleaning, validation, normalization, and quality reporting across all datasets."""
    processed_dir.mkdir(parents=True, exist_ok=True)
    public_out = processed_dir / "public"
    synthetic_out = processed_dir / "synthetic"

    reports: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_separation_policy": (
            "Public Jira datasets and Synthetic project datasets are cleaned and exported into "
            "distinct directories (processed/public vs processed/synthetic) with explicit "
            "data_origin, is_synthetic, source_license, and target_scope metadata."
        ),
        "public": {},
        "synthetic": {},
    }

    # 1. Public MA-PMO Jira Release Slip (k14 and k28 splits)
    slip_dir = raw_dir / "jira_release_slip"
    for split_cfg in ("k14", "k28"):
        for split_name in ("train", "test"):
            pq_path = slip_dir / split_cfg / f"{split_name}.parquet"
            if pq_path.exists():
                df = pd.read_parquet(pq_path)
                cfg = CleaningConfig(
                    dataset_name=f"jira_release_slip_{split_cfg}_{split_name}",
                    data_origin="public",
                    is_synthetic=False,
                    source_name="Hugging Face ma-pmo/jira-release-slip (Zenodo v7 Public Jira)",
                    source_license="CC BY 4.0",
                    target_scope="issue_level_slip",
                    schema_spec=PUBLIC_SCHEMA_SPECS["jira_release_slip"],
                    date_columns=("release_date",),
                    protected_target_columns=("slipped", "outcome"),
                )
                res = clean_table(df, cfg)
                reports["public"][cfg.dataset_name] = _export_result(
                    res, public_out / "jira_release_slip", f"{split_cfg}_{split_name}"
                )

    # 2. Public MA-PMO Jira Release Readiness (k14 and k28 splits)
    readiness_dir = raw_dir / "jira_release_readiness"
    for split_cfg in ("k14", "k28"):
        for split_name in ("train", "test"):
            pq_path = readiness_dir / split_cfg / f"{split_name}.parquet"
            if pq_path.exists():
                df = pd.read_parquet(pq_path)
                cfg = CleaningConfig(
                    dataset_name=f"jira_release_readiness_{split_cfg}_{split_name}",
                    data_origin="public",
                    is_synthetic=False,
                    source_name="Hugging Face ma-pmo/jira-release-readiness (Zenodo v7 Public Jira)",
                    source_license="CC BY 4.0",
                    target_scope="release_issue_slip_share",
                    schema_spec=PUBLIC_SCHEMA_SPECS["jira_release_readiness"],
                    date_columns=("release_date",),
                    protected_target_columns=("slipped", "slip_rate", "mostly_slipped"),
                )
                res = clean_table(df, cfg)
                reports["public"][cfg.dataset_name] = _export_result(
                    res, public_out / "jira_release_readiness", f"{split_cfg}_{split_name}"
                )

    # 3. Public MA-PMO Jira Sprint Delivery
    sprint_dir = raw_dir / "jira_sprint_delivery" / "sprints"
    for split_name in ("train", "test"):
        pq_path = sprint_dir / f"{split_name}.parquet"
        if pq_path.exists():
            df = pd.read_parquet(pq_path)
            cfg = CleaningConfig(
                dataset_name=f"jira_sprint_delivery_{split_name}",
                data_origin="public",
                is_synthetic=False,
                source_name="Hugging Face ma-pmo/jira-sprint-delivery (Zenodo v7 Public Jira)",
                source_license="CC BY 4.0",
                target_scope="sprint_delivery_rate",
                schema_spec=PUBLIC_SCHEMA_SPECS["jira_sprint_delivery"],
                date_columns=("sprint_start", "sprint_end", "sprint_complete"),
                chronology_rules=(
                    ("sprint_start", "sprint_end", "sprint_end_before_start"),
                    ("sprint_start", "sprint_complete", "sprint_complete_before_start"),
                ),
                protected_target_columns=("done_share", "carried_over_share"),
            )
            res = clean_table(df, cfg)
            reports["public"][cfg.dataset_name] = _export_result(
                res, public_out / "jira_sprint_delivery", split_name
            )

    # 4. Kaggle Agile Jira Sample (including 104-duplicate validation on issue_status_history.csv)
    kaggle_dir = raw_dir / "kaggle_agile_jira_sample"
    kaggle_specs = [
        (
            "projects",
            "projects.csv",
            PUBLIC_SCHEMA_SPECS["kaggle_agile_projects"],
            ("project_id",),
            (),
            (),
            None,
        ),
        (
            "releases",
            "releases.csv",
            PUBLIC_SCHEMA_SPECS["kaggle_agile_releases"],
            ("release_id",),
            ("release_date",),
            (),
            None,
        ),
        (
            "sprints",
            "sprints.csv",
            PUBLIC_SCHEMA_SPECS["kaggle_agile_sprints"],
            ("sprint_id",),
            ("start_date", "end_date"),
            (("start_date", "end_date", "sprint_end_before_start"),),
            None,
        ),
        (
            "issues",
            "issues.csv",
            PUBLIC_SCHEMA_SPECS["kaggle_agile_issues"],
            ("issue_id",),
            ("created_at", "resolved_at"),
            (("created_at", "resolved_at", "resolved_before_created"),),
            {"current_status": "status", "priority": "priority", "issue_type": "issue_type"},
        ),
        (
            "issue_status_history",
            "issue_status_history.csv",
            PUBLIC_SCHEMA_SPECS["kaggle_agile_issue_status_history"],
            None,  # Exact full-row deduplication validates the 104 duplicate rows
            ("changed_at",),
            (),
            {"status": "status"},
        ),
        (
            "epics",
            "epics.csv",
            PUBLIC_SCHEMA_SPECS["kaggle_agile_epics"],
            ("epic_id",),
            (),
            (),
            None,
        ),
        (
            "release_issues",
            "release_issues.csv",
            PUBLIC_SCHEMA_SPECS["kaggle_agile_release_issues"],
            ("release_id", "issue_id"),
            (),
            (),
            None,
        ),
        (
            "teams",
            "teams.csv",
            PUBLIC_SCHEMA_SPECS["kaggle_agile_teams"],
            ("team_id",),
            (),
            (),
            None,
        ),
        (
            "team_members",
            "team_members.csv",
            PUBLIC_SCHEMA_SPECS["kaggle_agile_team_members"],
            ("member_id",),
            (),
            (),
            None,
        ),
    ]
    for tbl_key, filename, schema_spec, dedup_keys, dt_cols, chron_rules, cat_cols in kaggle_specs:
        csv_path = kaggle_dir / filename
        if csv_path.exists():
            df = pd.read_csv(csv_path)
            cfg = CleaningConfig(
                dataset_name=f"kaggle_agile_{tbl_key}",
                data_origin="public",
                is_synthetic=False,
                source_name="Kaggle chadwambles/sample-jira-data-for-agile-analysis",
                source_license="CC0: Public Domain",
                target_scope="agile_workflow_sample",
                schema_spec=schema_spec,
                dedup_subset=dedup_keys,
                date_columns=dt_cols,
                chronology_rules=chron_rules,
                category_columns=cat_cols,
                protected_target_columns=("resolved_at",),
            )
            res = clean_table(df, cfg)
            reports["public"][cfg.dataset_name] = _export_result(
                res, public_out / "kaggle_agile_jira_sample", tbl_key
            )

    # 5. Synthetic Software Project Tables (all 8 tables)
    synthetic_table_configs = [
        (
            "projects",
            ("project_id",),
            ("planned_start_date", "planned_end_date", "actual_end_date"),
            (
                ("planned_start_date", "planned_end_date", "planned_end_before_start"),
                ("planned_start_date", "actual_end_date", "actual_end_before_start"),
            ),
            {"project_type": "project_type", "methodology": "methodology", "status": "status"},
            ("actual_end_date",),
        ),
        (
            "releases",
            ("release_id",),
            ("baseline_deadline", "actual_release_date"),
            (),
            None,
            ("actual_release_date", "release_delayed"),
        ),
        (
            "sprints",
            ("sprint_id",),
            ("start_date", "end_date"),
            (("start_date", "end_date", "sprint_end_before_start"),),
            {"status": "status"},
            (),
        ),
        (
            "resources",
            ("resource_id",),
            ("effective_from", "effective_to"),
            (("effective_from", "effective_to", "effective_to_before_from"),),
            None,
            ("effective_to",),
        ),
        (
            "tasks",
            ("task_id",),
            ("created_at", "due_date", "completed_at"),
            (
                ("created_at", "due_date", "due_before_created"),
                ("created_at", "completed_at", "completed_before_created"),
            ),
            {"task_type": "issue_type", "priority": "priority", "final_status": "status"},
            ("completed_at",),
        ),
        (
            "task_dependencies",
            ("dependency_id",),
            ("created_at", "resolved_at"),
            (("created_at", "resolved_at", "resolved_before_created"),),
            None,
            ("resolved_at",),
        ),
        (
            "task_status_history",
            ("history_id",),
            ("changed_at",),
            (),
            {"to_status": "status"},
            (),
        ),
        (
            "project_snapshots",
            ("snapshot_id",),
            ("snapshot_timestamp",),
            (),
            None,
            ("release_delayed",),
        ),
    ]

    for tbl_name, dedup_keys, dt_cols, chron_rules, cat_cols, protected_cols in synthetic_table_configs:
        pq_path = synthetic_dir / f"{tbl_name}.parquet"
        if pq_path.exists():
            df = pd.read_parquet(pq_path)
            cfg = CleaningConfig(
                dataset_name=f"synthetic_{tbl_name}",
                data_origin="synthetic",
                is_synthetic=True,
                source_name="ProjectPulse AI Synthetic Generator (seed=42)",
                source_license="Internal Synthetic (MIT code)",
                target_scope="project_release_delay",
                schema_spec=SYNTHETIC_SCHEMA_SPECS[tbl_name],
                dedup_subset=dedup_keys,
                date_columns=dt_cols,
                chronology_rules=chron_rules,
                category_columns=cat_cols,
                protected_target_columns=protected_cols,
            )
            res = clean_table(df, cfg)
            reports["synthetic"][tbl_name] = _export_result(res, synthetic_out, tbl_name)

    # Aggregate summary metrics
    total_public_in = sum(r["rows_input"] for r in reports["public"].values())
    total_public_out = sum(r["rows_output"] for r in reports["public"].values())
    total_syn_in = sum(r["rows_input"] for r in reports["synthetic"].values())
    total_syn_out = sum(r["rows_output"] for r in reports["synthetic"].values())
    total_dups_removed = sum(
        r["deduplication"]["total_duplicates_removed"]
        for group in (reports["public"].values(), reports["synthetic"].values())
        for r in group
    )
    all_schemas_valid = all(
        r["schema_validation"]["valid"]
        for group in (reports["public"].values(), reports["synthetic"].values())
        for r in group
    )
    reports["summary"] = {
        "public_tables_cleaned": len(reports["public"]),
        "synthetic_tables_cleaned": len(reports["synthetic"]),
        "public_rows_input": total_public_in,
        "public_rows_output": total_public_out,
        "synthetic_rows_input": total_syn_in,
        "synthetic_rows_output": total_syn_out,
        "total_duplicates_removed_and_audited": total_dups_removed,
        "all_schemas_valid": all_schemas_valid,
    }

    agg_path = processed_dir / "aggregate_quality_report.json"
    agg_path.write_text(json.dumps(reports, indent=2), encoding="utf-8")
    return reports
