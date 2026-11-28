"""Unit and data-contract tests for Phase 3 validation, normalization, and cleaning."""

from pathlib import Path

import pandas as pd

from machine_learning.config import RAW_DATA_DIR
from machine_learning.preprocessing.cleaner import (
    CleaningConfig,
    clean_table,
    deduplicate_dataframe,
    parse_and_validate_dates,
    profile_and_handle_missing,
)
from machine_learning.preprocessing.normalizer import normalize_categorical_columns
from machine_learning.preprocessing.schema_validator import (
    ColumnRule,
    DatasetSchemaSpec,
    PUBLIC_SCHEMA_SPECS,
    validate_dataframe_schema,
)


def test_schema_validator_detects_missing_columns_dtype_nulls_and_bounds() -> None:
    """Schema validator must flag missing columns, bad dtypes, nulls, and out-of-range values."""
    spec = DatasetSchemaSpec(
        dataset_name="test_contract",
        required_columns=("project_id", "story_points", "progress", "required_col"),
        column_rules=(
            ColumnRule("project_id", "string", nullable=False),
            ColumnRule("story_points", "int", nullable=False, min_value=1),
            ColumnRule("progress", "numeric", nullable=False, min_value=0.0, max_value=100.0),
        ),
    )
    df = pd.DataFrame(
        {
            "project_id": ["P1", None],
            "story_points": ["not_an_int", "5"],  # dtype mismatch
            "progress": [120.0, -5.0],  # range violations
        }
    )
    report = validate_dataframe_schema(df, spec)
    assert report["valid"] is False
    assert report["missing_columns"] == ["required_col"]
    assert "story_points" in report["dtype_mismatches"]
    assert report["unexpected_null_columns"]["project_id"] == 1
    assert report["range_violations"]["progress"] == {"below_min": 1, "above_max": 1}


def test_deduplicate_preserves_audit_trail_and_kaggle_104_duplicates() -> None:
    """Deduplication must remove exact/key duplicates and preserve removed rows for auditing."""
    df = pd.DataFrame(
        {
            "id": [1, 1, 2, 3],
            "status": ["TODO", "TODO", "DONE", "DONE"],
        }
    )
    cleaned, removed, stats = deduplicate_dataframe(df, subset=("id",))
    assert len(cleaned) == 3
    assert len(removed) == 1
    assert stats["exact_duplicates_removed"] == 1
    assert removed["duplicate_reason"].iloc[0] == "exact_duplicate_row"

    # Verify against real Kaggle issue_status_history.csv if present on disk
    kaggle_hist = RAW_DATA_DIR / "kaggle_agile_jira_sample" / "issue_status_history.csv"
    if kaggle_hist.exists():
        k_df = pd.read_csv(kaggle_hist)
        k_cleaned, k_removed, k_stats = deduplicate_dataframe(k_df, subset=None)
        assert k_stats["rows_before"] == 3152
        assert k_stats["exact_duplicates_removed"] == 104
        assert k_stats["rows_after"] == 3048
        assert len(k_removed) == 104
        assert len(k_cleaned) == 3048


def test_missing_value_handler_preserves_null_target_labels() -> None:
    """Protected target labels and completion dates must never be fabricated."""
    df = pd.DataFrame(
        {
            "project_id": ["P1", "P2"],
            "is_completed": [True, False],
            "actual_release_date": ["2025-05-01", None],
            "release_delayed": pd.Series([1, pd.NA], dtype="Int64"),
            "scope_change_count": [2.0, None],
        }
    )
    handled, stats = profile_and_handle_missing(
        df,
        protected_target_columns=("release_delayed", "actual_release_date"),
        numeric_fill_zero_columns=("scope_change_count",),
    )
    assert pd.isna(handled.loc[1, "release_delayed"])
    assert pd.isna(handled.loc[1, "actual_release_date"])
    assert handled.loc[1, "scope_change_count"] == 0.0
    assert bool(handled.loc[1, "scope_change_count_was_missing"]) is True
    assert bool(handled.loc[1, "has_actual_release_date"]) is False
    assert stats["protected_targets_preserved_nulls"]["release_delayed"] == 1


def test_category_normalization_preserves_raw_audit_columns() -> None:
    """Categorical normalization must standardize values and preserve <col>_raw columns."""
    df = pd.DataFrame(
        {
            "status": ["In Progress", "Selected for Development", "Code Review", "Blocked", "Done"],
            "priority": ["P1", "P2", "P3", "P4", "Major"],
            "issue_type": ["Story", "Bug", "Sub-task", "Epic", "User Story"],
            "project_type": ["Web", "Mobile Application", "API", "Agile", "Enterprise Software"],
            "methodology": ["Scrum", "Kanban", "Agile Scrum", "Hybrid", "Waterfall"],
        }
    )
    norm_df, stats = normalize_categorical_columns(
        df,
        {
            "status": "status",
            "priority": "priority",
            "issue_type": "issue_type",
            "project_type": "project_type",
            "methodology": "methodology",
        },
    )
    assert norm_df["status"].tolist() == ["IN_PROGRESS", "TODO", "IN_REVIEW", "BLOCKED", "DONE"]
    assert norm_df["status_raw"].tolist() == ["In Progress", "Selected for Development", "Code Review", "Blocked", "Done"]
    assert norm_df["priority"].tolist() == ["CRITICAL", "HIGH", "MEDIUM", "LOW", "HIGH"]
    assert norm_df["issue_type"].tolist() == ["story", "bug", "task", "epic", "story"]
    assert norm_df["project_type"].tolist() == ["web_app", "mobile_app", "api_service", "agile_software", "enterprise_software"]
    assert norm_df["methodology"].tolist() == ["agile_scrum", "kanban", "agile_scrum", "hybrid", "waterfall"]
    assert stats["status"]["values_transformed"] == 5


def test_date_validation_flags_invalid_and_chronology_anomalies_on_non_default_index() -> None:
    """Invalid and inverted dates must be flagged without dropping rows, even with filtered index."""
    raw_df = pd.DataFrame(
        {
            "created_at": ["2025-01-10", "2025-02-01", "not-a-date", "2025-03-01"],
            "completed_at": ["2025-01-20", "2025-01-15", "2025-02-10", None],
        }
    )
    # Use a filtered non-0..N index to verify positional safety
    filtered_df = raw_df.iloc[[1, 2, 3]].copy()

    dated_df, stats = parse_and_validate_dates(
        filtered_df,
        date_columns=("created_at", "completed_at"),
        chronology_rules=(("created_at", "completed_at", "completed_before_created"),),
    )
    assert len(dated_df) == 3  # Zero rows dropped
    assert stats["invalid_dates_by_column"]["created_at"] == 1
    assert stats["chronology_violations"]["completed_before_created"] == 1
    assert bool(dated_df.iloc[0]["has_date_anomaly"]) is True
    assert "completed_before_created" in str(dated_df.iloc[0]["date_anomaly_reason"])
    assert bool(dated_df.iloc[1]["has_date_anomaly"]) is True
    assert "invalid_date:created_at" in str(dated_df.iloc[1]["date_anomaly_reason"])
    assert dated_df.iloc[1]["created_at_raw"] == "not-a-date"
    assert bool(dated_df.iloc[2]["has_date_anomaly"]) is False


def test_clean_table_is_repeatable_and_enforces_dataset_separation() -> None:
    """Running clean_table twice on identical input must yield identical outputs and origin tags."""
    df = pd.DataFrame(
        {
            "issue_id": [1, 1, 2],
            "issue_key": ["PROJA-1", "PROJA-1", "PROJA-2"],
            "project_id": [1, 1, 1],
            "team_id": [1, 1, 1],
            "epic_id": [1, 1, 1],
            "assignee_id": [2, 2, 2],
            "issue_type": ["Story", "Story", "Bug"],
            "priority": ["P2", "P2", "P1"],
            "summary": ["A", "A", "B"],
            "created_at": ["2025-01-01 10:00:00", "2025-01-01 10:00:00", "2025-01-02 10:00:00"],
            "resolved_at": ["2025-01-05 10:00:00", "2025-01-05 10:00:00", None],
            "story_points": [3, 3, 5],
            "current_status": ["Done", "Done", "In Progress"],
            "sprint_id": [1, 1, 1],
        }
    )
    cfg = CleaningConfig(
        dataset_name="kaggle_agile_issues",
        data_origin="public",
        is_synthetic=False,
        source_name="Kaggle sample",
        source_license="CC0: Public Domain",
        target_scope="agile_workflow_sample",
        schema_spec=PUBLIC_SCHEMA_SPECS["kaggle_agile_issues"],
        dedup_subset=("issue_id",),
        date_columns=("created_at", "resolved_at"),
        chronology_rules=(("created_at", "resolved_at", "resolved_before_created"),),
        category_columns={"current_status": "status", "priority": "priority", "issue_type": "issue_type"},
        protected_target_columns=("resolved_at",),
    )

    res_a = clean_table(df, cfg)
    res_b = clean_table(df, cfg)

    pd.testing.assert_frame_equal(res_a.cleaned_df, res_b.cleaned_df)
    pd.testing.assert_frame_equal(res_a.removed_duplicates_df, res_b.removed_duplicates_df)
    assert res_a.report["schema_validation"]["valid"] is True
    assert res_a.cleaned_df["data_origin"].unique().tolist() == ["public"]
    assert res_a.cleaned_df["is_synthetic"].unique().tolist() == [False]
    assert res_a.cleaned_df["target_scope"].unique().tolist() == ["agile_workflow_sample"]


def test_phase3_report_generator_renders_markdown(tmp_path: Path) -> None:
    """Phase 3 report generator must synthesize Markdown cleanly from aggregate JSON."""
    import json
    from machine_learning.evaluation.phase3_report import generate_phase3_report_markdown

    agg_payload = {
        "generated_at_utc": "2026-11-28T00:00:00+00:00",
        "dataset_separation_policy": "Strict separation.",
        "public": {
            "sample_pub": {
                "source_license": "CC0",
                "target_scope": "agile_workflow_sample",
                "rows_input": 10,
                "rows_output": 9,
                "schema_validation": {"valid": True},
                "deduplication": {"total_duplicates_removed": 1},
                "missing_values": {"missing_before": {}, "protected_targets_preserved_nulls": {}},
                "category_normalization": {},
                "date_validation": {"total_flagged_rows": 0, "chronology_violations": {}, "invalid_dates_by_column": {}},
                "outputs": {"removed_duplicates_csv": "sample_removed.csv"},
            }
        },
        "synthetic": {},
        "summary": {
            "public_tables_cleaned": 1,
            "synthetic_tables_cleaned": 0,
            "public_rows_input": 10,
            "public_rows_output": 9,
            "synthetic_rows_input": 0,
            "synthetic_rows_output": 0,
            "total_duplicates_removed_and_audited": 1,
            "all_schemas_valid": True,
        },
    }
    (tmp_path / "aggregate_quality_report.json").write_text(json.dumps(agg_payload), encoding="utf-8")
    out_md = tmp_path / "PHASE3_REPORT.md"
    rendered = generate_phase3_report_markdown(processed_dir=tmp_path, output_path=out_md)
    assert out_md.exists()
    assert "`sample_pub`" in rendered
    assert "Total duplicate rows removed & preserved in audit CSVs:** 1" in rendered
