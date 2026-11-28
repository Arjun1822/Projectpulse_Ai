"""Reusable, non-destructive data cleaning utilities for ProjectPulse AI."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

from machine_learning.preprocessing.normalizer import normalize_categorical_columns
from machine_learning.preprocessing.schema_validator import DatasetSchemaSpec, validate_dataframe_schema


@dataclass(frozen=True)
class CleaningConfig:
    """Dataset-specific cleaning specification."""

    dataset_name: str
    data_origin: str  # "public" or "synthetic"
    is_synthetic: bool
    source_name: str
    source_license: str
    target_scope: str
    schema_spec: DatasetSchemaSpec | None = None
    dedup_subset: tuple[str, ...] | None = None
    date_columns: tuple[str, ...] = ()
    chronology_rules: tuple[tuple[str, str, str], ...] = ()
    category_columns: dict[str, str] | None = None
    protected_target_columns: tuple[str, ...] = ()
    numeric_fill_zero_columns: tuple[str, ...] = ()


@dataclass
class CleaningResult:
    """Container holding cleaned data, removed-duplicate audit trail, and JSON report."""

    cleaned_df: pd.DataFrame
    removed_duplicates_df: pd.DataFrame
    report: dict[str, Any]


def deduplicate_dataframe(
    df: pd.DataFrame,
    subset: tuple[str, ...] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Remove duplicate records while preserving every removed row for auditing."""
    rows_before = int(len(df))
    exact_mask = df.duplicated(keep="first")
    exact_removed = df.loc[exact_mask].copy()
    if len(exact_removed) > 0:
        exact_removed["duplicate_reason"] = "exact_duplicate_row"

    deduped = df.loc[~exact_mask].copy()

    key_removed = pd.DataFrame(columns=list(df.columns) + ["duplicate_reason"])
    if subset:
        active_subset = [col for col in subset if col in deduped.columns]
        if active_subset:
            key_mask = deduped.duplicated(subset=active_subset, keep="first")
            if key_mask.any():
                key_removed = deduped.loc[key_mask].copy()
                key_removed["duplicate_reason"] = f"duplicate_key:{','.join(active_subset)}"
                deduped = deduped.loc[~key_mask].copy()

    removed_all = (
        pd.concat([exact_removed, key_removed], ignore_index=True)
        if len(exact_removed) > 0 or len(key_removed) > 0
        else pd.DataFrame(columns=list(df.columns) + ["duplicate_reason"])
    )
    deduped = deduped.reset_index(drop=True)

    stats = {
        "rows_before": rows_before,
        "exact_duplicates_removed": int(len(exact_removed)),
        "key_duplicates_removed": int(len(key_removed)),
        "total_duplicates_removed": int(len(removed_all)),
        "rows_after": int(len(deduped)),
        "dedup_subset": list(subset) if subset else None,
    }
    return deduped, removed_all, stats


def profile_and_handle_missing(
    df: pd.DataFrame,
    protected_target_columns: tuple[str, ...] = (),
    numeric_fill_zero_columns: tuple[str, ...] = (),
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Measure missingness before/after and handle allowed numeric nulls without fabricating targets."""
    out = df.copy()
    row_count = int(len(out))

    def _missing_snapshot(frame: pd.DataFrame) -> dict[str, dict[str, float | int]]:
        snap: dict[str, dict[str, float | int]] = {}
        for col in frame.columns:
            cnt = int(frame[col].isna().sum())
            pct = round(cnt / row_count * 100.0, 4) if row_count > 0 else 0.0
            if cnt > 0:
                snap[str(col)] = {"count": cnt, "pct": pct}
        return snap

    missing_before = _missing_snapshot(out)
    imputed_columns: dict[str, int] = {}

    for col in numeric_fill_zero_columns:
        if col in out.columns and col not in protected_target_columns:
            nulls = int(out[col].isna().sum())
            if nulls > 0:
                out[f"{col}_was_missing"] = out[col].isna()
                out[col] = out[col].fillna(0)
                imputed_columns[col] = nulls

    # Preserve indicator flags for nullable resolution/completion timestamps without touching values
    for nullable_ts_col in ("resolved_at", "completed_at", "actual_release_date", "actual_end_date"):
        if nullable_ts_col in out.columns and f"has_{nullable_ts_col}" not in out.columns:
            out[f"has_{nullable_ts_col}"] = out[nullable_ts_col].notna()

    missing_after = _missing_snapshot(out)
    protected_null_counts = {
        col: int(out[col].isna().sum())
        for col in protected_target_columns
        if col in out.columns
    }
    return out, {
        "missing_before": missing_before,
        "missing_after": missing_after,
        "imputed_columns": imputed_columns,
        "protected_targets_preserved_nulls": protected_null_counts,
    }


def parse_and_validate_dates(
    df: pd.DataFrame,
    date_columns: tuple[str, ...] = (),
    chronology_rules: tuple[tuple[str, str, str], ...] = (),
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Parse timestamps consistently to UTC and flag invalid or chronologically impossible rows."""
    out = df.copy()
    anomaly_reasons: list[list[str]] = [[] for _ in range(len(out))]
    invalid_dates_by_col: dict[str, int] = {}

    for col in date_columns:
        if col not in out.columns:
            continue
        raw_series = out[col]
        non_null_mask = raw_series.notna() & (raw_series.astype(str).str.strip() != "")
        parsed = pd.to_datetime(raw_series, utc=True, errors="coerce", format="mixed")
        invalid_mask = non_null_mask & parsed.isna()
        invalid_count = int(invalid_mask.sum())
        invalid_dates_by_col[col] = invalid_count
        if invalid_count > 0:
            out[f"{col}_raw"] = raw_series.astype("string")
            for pos, is_bad in enumerate(invalid_mask.tolist()):
                if is_bad:
                    anomaly_reasons[pos].append(f"invalid_date:{col}")
        out[col] = parsed

    chronology_violations: dict[str, int] = {}
    for earlier_col, later_col, rule_name in chronology_rules:
        if earlier_col not in out.columns or later_col not in out.columns:
            continue
        both_present = out[earlier_col].notna() & out[later_col].notna()
        bad_mask = both_present & (out[later_col] < out[earlier_col])
        bad_count = int(bad_mask.sum())
        chronology_violations[rule_name] = bad_count
        if bad_count > 0:
            for pos, is_bad in enumerate(bad_mask.tolist()):
                if is_bad:
                    anomaly_reasons[pos].append(rule_name)

    reason_strings = [";".join(reasons) if reasons else None for reasons in anomaly_reasons]
    out["has_date_anomaly"] = pd.Series([bool(r) for r in reason_strings], index=out.index, dtype="bool")
    out["date_anomaly_reason"] = pd.Series(reason_strings, index=out.index, dtype="string")

    return out, {
        "date_columns_parsed": [c for c in date_columns if c in out.columns],
        "invalid_dates_by_column": invalid_dates_by_col,
        "chronology_violations": chronology_violations,
        "total_flagged_rows": int(out["has_date_anomaly"].sum()),
    }


def clean_table(df: pd.DataFrame, config: CleaningConfig) -> CleaningResult:
    """Execute schema validation, deduplication, missingness, normalization, and date validation."""
    validation_report = (
        validate_dataframe_schema(df, config.schema_spec)
        if config.schema_spec is not None
        else {"dataset_name": config.dataset_name, "valid": True, "skipped": True}
    )

    deduped_df, removed_df, dedup_stats = deduplicate_dataframe(df, subset=config.dedup_subset)
    missing_df, missing_stats = profile_and_handle_missing(
        deduped_df,
        protected_target_columns=config.protected_target_columns,
        numeric_fill_zero_columns=config.numeric_fill_zero_columns,
    )
    if config.category_columns:
        norm_df, norm_stats = normalize_categorical_columns(missing_df, config.category_columns)
    else:
        norm_df, norm_stats = missing_df, {}

    dated_df, date_stats = parse_and_validate_dates(
        norm_df,
        date_columns=config.date_columns,
        chronology_rules=config.chronology_rules,
    )

    # Stamp explicit provenance & dataset-separation fields
    dated_df["data_origin"] = config.data_origin
    dated_df["is_synthetic"] = config.is_synthetic
    dated_df["source_dataset_key"] = config.dataset_name
    dated_df["source_license"] = config.source_license
    dated_df["target_scope"] = config.target_scope

    # Ensure string/object columns serialize cleanly to Parquet
    for obj_col in dated_df.select_dtypes(include=["object"]).columns:
        dated_df[obj_col] = dated_df[obj_col].astype("string")

    report = {
        "dataset_name": config.dataset_name,
        "data_origin": config.data_origin,
        "is_synthetic": config.is_synthetic,
        "source_name": config.source_name,
        "source_license": config.source_license,
        "target_scope": config.target_scope,
        "rows_input": int(len(df)),
        "rows_output": int(len(dated_df)),
        "schema_validation": validation_report,
        "deduplication": dedup_stats,
        "missing_values": missing_stats,
        "category_normalization": norm_stats,
        "date_validation": date_stats,
    }
    return CleaningResult(cleaned_df=dated_df, removed_duplicates_df=removed_df, report=report)
