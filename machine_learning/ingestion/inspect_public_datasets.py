"""Inspect downloaded public datasets and measure exact schemas and quality metrics."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from machine_learning.config import RAW_DATA_DIR


def _inspect_dataframe(df: pd.DataFrame, file_label: str) -> dict[str, Any]:
    """Compute factual schema, missingness, duplicates, and target diagnostics."""
    row_count = int(len(df))
    col_count = int(len(df.columns))
    missing_counts = df.isna().sum()
    missing_pct = {
        str(col): round(float(missing_counts[col] / row_count * 100.0), 4) if row_count > 0 else 0.0
        for col in df.columns
    }
    dtypes = {str(col): str(df[col].dtype) for col in df.columns}
    # Check duplicate rows across hashable columns cleanly
    try:
        duplicate_rows = int(df.duplicated().sum())
    except TypeError:
        duplicate_rows = int(df.astype(str).duplicated().sum())

    # Search for any HRIS project key/name occurrences across object/string columns
    hris_matches: dict[str, int] = {}
    for col in df.select_dtypes(include=["object", "string", "category"]).columns:
        series_str = df[col].dropna().astype(str)
        hits = int(series_str.str.contains(r"\bhris\b", case=False, regex=True).sum())
        if hits > 0:
            hris_matches[str(col)] = hits

    # Summarize candidate target / outcome columns
    target_summary: dict[str, Any] = {}
    for candidate in ("slipped", "slip_share", "any_slipped", "all_slipped", "completed", "status", "resolution", "delay", "delayed"):
        if candidate in df.columns:
            col_s = df[candidate]
            if pd.api.types.is_numeric_dtype(col_s) or pd.api.types.is_bool_dtype(col_s):
                target_summary[candidate] = {
                    "non_null": int(col_s.notna().sum()),
                    "mean": round(float(col_s.mean()), 6) if col_s.notna().any() else None,
                    "min": float(col_s.min()) if col_s.notna().any() else None,
                    "max": float(col_s.max()) if col_s.notna().any() else None,
                    "value_counts_top10": {str(k): int(v) for k, v in col_s.value_counts(dropna=False).head(10).items()},
                }
            else:
                target_summary[candidate] = {
                    "non_null": int(col_s.notna().sum()),
                    "nunique": int(col_s.nunique(dropna=True)),
                    "value_counts_top10": {str(k): int(v) for k, v in col_s.value_counts(dropna=False).head(10).items()},
                }

    # Summarize collection/project distribution if present
    group_counts: dict[str, dict[str, int]] = {}
    for group_col in ("collection", "project", "project_key", "Project Key", "Project Name"):
        if group_col in df.columns:
            group_counts[group_col] = {
                str(k): int(v)
                for k, v in df[group_col].value_counts(dropna=False).head(15).items()
            }

    # Summarize numeric extremes / anomalies
    numeric_summary: dict[str, dict[str, float | None]] = {}
    for num_col in df.select_dtypes(include=[np.number]).columns[:25]:
        s = df[num_col].dropna()
        if len(s) > 0:
            numeric_summary[str(num_col)] = {
                "min": round(float(s.min()), 4),
                "median": round(float(s.median()), 4),
                "mean": round(float(s.mean()), 4),
                "max": round(float(s.max()), 4),
                "negative_count": int((s < 0).sum()),
            }

    return {
        "file": file_label,
        "rows": row_count,
        "columns": col_count,
        "column_names": [str(c) for c in df.columns],
        "dtypes": dtypes,
        "missing_counts": {str(k): int(v) for k, v in missing_counts.items()},
        "missing_percentages": missing_pct,
        "duplicate_rows": duplicate_rows,
        "hris_token_matches": hris_matches,
        "target_summary": target_summary,
        "group_counts_top15": group_counts,
        "numeric_summary": numeric_summary,
    }


def _load_tabular_file(path: Path) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix == ".parquet":
        return pd.read_parquet(path)
    if suffix == ".csv":
        return pd.read_csv(path, low_memory=False)
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    raise ValueError(f"Unsupported tabular file type: {path}")


def inspect_downloaded_datasets(raw_dir: Path = RAW_DATA_DIR) -> dict[str, Any]:
    """Inspect all tabular data files inside raw_dir and save inspection_report.json."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = raw_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    report: dict[str, Any] = {
        "inspected_at_utc": datetime.now(timezone.utc).isoformat(),
        "manifest_present": manifest_path.exists(),
        "datasets": {},
    }

    seen_keys: set[str] = set()
    for dataset_dir in sorted(p for p in raw_dir.iterdir() if p.is_dir()):
        key = dataset_dir.name
        seen_keys.add(key)
        ds_entry: dict[str, Any] = {
            "meta": manifest.get("datasets", {}).get(key, {}),
            "files_inspected": [],
            "total_rows": 0,
            "errors": [],
        }
        tabular_files = sorted(
            [
                p
                for p in dataset_dir.rglob("*")
                if p.is_file() and p.suffix.lower() in {".parquet", ".csv", ".xlsx", ".xls"}
            ]
        )
        for data_file in tabular_files:
            rel_name = str(data_file.relative_to(dataset_dir)).replace("\\", "/")
            try:
                df = _load_tabular_file(data_file)
                stats = _inspect_dataframe(df, rel_name)
                ds_entry["files_inspected"].append(stats)
                ds_entry["total_rows"] += stats["rows"]
            except Exception as exc:  # noqa: BLE001
                ds_entry["errors"].append(f"{rel_name}: {type(exc).__name__}: {exc}")

        report["datasets"][key] = ds_entry

    for key, meta in manifest.get("datasets", {}).items():
        if key not in seen_keys:
            report["datasets"][key] = {
                "meta": meta,
                "files_inspected": [],
                "total_rows": 0,
                "errors": [meta["error"]] if meta.get("error") else [],
            }

    out_path = raw_dir / "inspection_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    summary = inspect_downloaded_datasets()
    for name, info in summary["datasets"].items():
        print(f"{name}: total_rows={info['total_rows']}, files={len(info['files_inspected'])}, errors={len(info['errors'])}")
