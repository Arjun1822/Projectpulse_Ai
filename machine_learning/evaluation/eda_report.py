"""Generate factual EDA and quality reports from public and synthetic datasets."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import pandas as pd

from machine_learning.config import DOCS_DIR, RAW_DATA_DIR, SYNTHETIC_DATA_DIR


def generate_phase2_eda_markdown(
    raw_dir: Path = RAW_DATA_DIR,
    synthetic_dir: Path = SYNTHETIC_DATA_DIR,
    output_path: Path = DOCS_DIR / "PHASE2_EDA_REPORT.md",
) -> str:
    """Build docs/PHASE2_EDA_REPORT.md strictly from measured inspection and audit files."""
    inspection_path = raw_dir / "inspection_report.json"
    manifest_path = raw_dir / "manifest.json"
    syn_manifest_path = synthetic_dir / "synthetic_generation_manifest.json"
    audit_path = synthetic_dir / "quality_audit_report.json"

    inspection = json.loads(inspection_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    syn_manifest = json.loads(syn_manifest_path.read_text(encoding="utf-8"))
    audit = json.loads(audit_path.read_text(encoding="utf-8"))

    snapshots_df = pd.read_parquet(synthetic_dir / "project_snapshots.parquet")

    lines: list[str] = [
        "# ProjectPulse AI — Phase 2 Exploratory Data Analysis (EDA) Report",
        "",
        f"> **Generated (UTC):** `{datetime.now(timezone.utc).isoformat()}`",
        "> **Scope:** Factual schema, missingness, duplicate, target-label, and distribution analysis across downloaded public Jira datasets and generated synthetic datasets.",
        "",
        "---",
        "",
        "## 1. Public Datasets Inventory & Provenance",
        "",
        f"**HRIS Jira Project Dataset Search Outcome:** {manifest.get('hris_jira_public_search_status', 'Not recorded')}",
        "",
        "| Dataset Key | Title | License | Version / Ref | Download Status | Total Rows | Source URL |",
        "| :--- | :--- | :--- | :--- | :--- | ---: | :--- |",
    ]

    for key, ds in inspection.get("datasets", {}).items():
        meta = ds.get("meta", {})
        lines.append(
            f"| `{key}` | {meta.get('title', key)} | `{meta.get('license_name', 'unknown')}` | "
            f"`{str(meta.get('version_ref', 'n/a'))[:12]}` | `{meta.get('download_status', 'unknown')}` | "
            f"{ds.get('total_rows', 0):,} | {meta.get('source_url', '')} |"
        )

    lines.extend(["", "## 2. Public Dataset File-Level Schema, Missingness & Duplicates", ""])

    for ds_idx, (key, ds) in enumerate(inspection.get("datasets", {}).items(), start=1):
        lines.append(f"### 2.{ds_idx} `{key}`")
        lines.append("")
        if ds.get("errors"):
            lines.append("**Inspection Errors:**")
            for err in ds["errors"]:
                lines.append(f"- `{err}`")
            lines.append("")
        files = ds.get("files_inspected", [])
        if not files:
            lines.append("_No tabular files were inspected for this entry._")
            lines.append("")
            continue
        lines.extend(
            [
                "| File | Rows | Columns | Exact Duplicate Rows | HRIS Token Matches |",
                "| :--- | ---: | ---: | ---: | :--- |",
            ]
        )
        for f in files:
            hris_str = ", ".join(f"{k}:{v}" for k, v in f.get("hris_token_matches", {}).items()) or "0"
            lines.append(
                f"| `{f['file']}` | {f['rows']:,} | {f['columns']} | {f['duplicate_rows']:,} | {hris_str} |"
            )
        lines.append("")

        # Show top columns with missing values for first/representative files
        for f in files:
            nonzero_missing = {k: v for k, v in f.get("missing_percentages", {}).items() if v > 0}
            if nonzero_missing:
                top_missing = sorted(nonzero_missing.items(), key=lambda x: x[1], reverse=True)[:10]
                formatted = ", ".join(f"`{col}` ({pct:.2f}%)" for col, pct in top_missing)
                lines.append(f"- **{f['file']} missing columns (top):** {formatted}")
            else:
                lines.append(f"- **{f['file']} missing columns:** None (0.00% across all {f['columns']} columns)")

            if f.get("target_summary"):
                for t_col, t_info in f["target_summary"].items():
                    if "mean" in t_info:
                        lines.append(
                            f"- **{f['file']} target `{t_col}`:** non_null={t_info['non_null']:,}, "
                            f"mean={t_info['mean']}, min={t_info['min']}, max={t_info['max']}"
                        )
                    else:
                        lines.append(
                            f"- **{f['file']} column `{t_col}`:** non_null={t_info['non_null']:,}, "
                            f"unique={t_info.get('nunique')}"
                        )
        lines.append("")

    lines.extend(
        [
            "## 3. Target Label & Leakage Analysis (Public vs ProjectPulse AI Objective)",
            "",
            "1. **Issue-level vs Release-level mismatch in `ma-pmo/jira-release-slip`:** Each row is an individual open Jira issue at T-14 or T-28 days before release, and the target (`slipped`) indicates whether that *issue* slipped out of its fixVersion — NOT whether the overall software project missed an approved baseline release deadline.",
            "2. **Release-level metrics in `ma-pmo/jira-release-readiness`:** Each row is one release, measuring `slip_share` (fraction of open issues that slipped). Crucially, as documented in `ma-pmo` provenance, Jira's `releaseDate` field is frequently updated in place and may reflect actual release completion rather than the original approved baseline deadline, and capacity/budget/assignee workload features are absent.",
            "3. **Kaggle Agile/Jira exports:** Useful for issue schema inspection (`Status`, `Issue Type`, `Priority`, `Story Points`, `Sprint`), but lack approved baseline release deadlines vs actual delivery timestamps across historical snapshots.",
            "4. **Conclusion:** Public Jira datasets are valuable for validating realistic Jira issue categories, slippage dynamics, and domain feature distributions, **not** as drop-in ground truth for ProjectPulse AI's corporate baseline-deadline delay target (`actual_release_date > baseline_deadline + tolerance_days`). Combining inspected public Jira schemas with the leakage-free synthetic generator (and future production/Jira OAuth ingestion) keeps target semantics consistent without fabricating labels.",
            "",
            "---",
            "",
            "## 4. Synthetic Dataset Statistics & Quality Audit",
            "",
            f"> **Disclaimer:** {syn_manifest.get('disclaimer')}",
            "",
            "| Table | Row Count | Origin Tag Verified | Duplicate Primary Keys |",
            "| :--- | ---: | :--- | ---: |",
        ]
    )

    for tbl_name, count in audit["counts"].items():
        origin_ok = audit["data_origin_labeling"].get(tbl_name, False)
        dups = audit["duplicate_primary_keys"].get(tbl_name, 0)
        lines.append(f"| `{tbl_name}` | {count:,} | `{origin_ok}` | {dups} |")

    lines.extend(
        [
            "",
            "### 4.1 Volume Thresholds & Integrity Audit",
            "",
            f"- `projects >= 1,000`: **{audit['thresholds_met']['projects_ge_1000']}** ({audit['counts']['projects']:,})",
            f"- `project_snapshots >= 10,000`: **{audit['thresholds_met']['snapshots_ge_10000']}** ({audit['counts']['project_snapshots']:,})",
            f"- `tasks >= 30,000`: **{audit['thresholds_met']['tasks_ge_30000']}** ({audit['counts']['tasks']:,})",
            f"- `resources >= 5,000`: **{audit['thresholds_met']['resources_ge_5000']}** ({audit['counts']['resources']:,})",
            f"- **Overall relational, temporal, origin & key audit passed:** `{audit['overall_passed']}`",
            "",
            "### 4.2 Synthetic Target & Scenario Distribution",
            "",
            f"- Completed projects: **{syn_manifest['completed_projects']:,}**; Incomplete (ongoing, `release_delayed = <NA>`): **{syn_manifest['incomplete_projects']:,}**",
            "",
            "| `release_delayed` (Releases) | Project Count |",
            "| :--- | ---: |",
        ]
    )
    for k, v in syn_manifest["release_delayed_distribution"].items():
        lines.append(f"| `{k}` | {v:,} |")

    lines.extend(["", "| Execution Scenario | Projects |", "| :--- | ---: |"])
    for k, v in syn_manifest["scenario_distribution"].items():
        lines.append(f"| `{k}` | {v:,} |")

    lines.extend(["", "| Project Type | Projects |", "| :--- | ---: |"])
    for k, v in syn_manifest["project_type_distribution"].items():
        lines.append(f"| `{k}` | {v:,} |")

    # Snapshot feature distributions segmented by release_delayed (completed projects only)
    labeled_snaps = snapshots_df.loc[snapshots_df["release_delayed"].notna()].copy()
    labeled_snaps["release_delayed_int"] = labeled_snaps["release_delayed"].astype(int)
    key_features = [
        "planned_progress",
        "actual_progress",
        "progress_deviation",
        "completion_rate",
        "overdue_task_ratio",
        "blocked_task_ratio",
        "critical_open_tasks",
        "scope_change_count",
        "team_capacity_ratio",
        "sprint_completion_rate",
        "task_reopen_rate",
        "defect_density",
    ]
    means_by_class = labeled_snaps.groupby("release_delayed_int")[key_features].mean()

    lines.extend(
        [
            "",
            "### 4.3 Snapshot Feature Means by Outcome (Completed Synthetic Projects Only)",
            "",
            "| Feature | On-Time (`release_delayed=0`) Mean | Delayed (`release_delayed=1`) Mean | Overall Std |",
            "| :--- | ---: | ---: | ---: |",
        ]
    )
    for feat in key_features:
        m0 = float(means_by_class.loc[0, feat]) if 0 in means_by_class.index else 0.0
        m1 = float(means_by_class.loc[1, feat]) if 1 in means_by_class.index else 0.0
        sd = float(labeled_snaps[feat].std())
        lines.append(f"| `{feat}` | {m0:.4f} | {m1:.4f} | {sd:.4f} |")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    content = "\n".join(lines) + "\n"
    output_path.write_text(content, encoding="utf-8")
    return content
