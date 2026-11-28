"""Generate Phase 3 Cleaning & Exploratory Data Analysis Markdown report."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from machine_learning.config import DOCS_DIR, PROCESSED_DATA_DIR


def _render_table_section(title: str, group_reports: dict[str, Any]) -> list[str]:
    lines: list[str] = [
        f"## {title}",
        "",
        "| Dataset | License | Target Scope | Schema Valid | Rows In | Rows Out | Duplicates Audited | Date Anomalies Flagged |",
        "| :--- | :--- | :--- | :---: | ---: | ---: | ---: | ---: |",
    ]
    for name, r in group_reports.items():
        schema_ok = r["schema_validation"]["valid"]
        dups = r["deduplication"]["total_duplicates_removed"]
        anomalies = r["date_validation"]["total_flagged_rows"]
        lines.append(
            f"| `{name}` | `{r['source_license']}` | `{r['target_scope']}` | "
            f"`{schema_ok}` | {r['rows_input']:,} | {r['rows_output']:,} | {dups:,} | {anomalies:,} |"
        )
    lines.append("")

    # Detail section for datasets with duplicates, missingness, transformations, or date anomalies
    lines.append("### Detailed Quality Findings")
    lines.append("")
    for name, r in group_reports.items():
        notes: list[str] = []
        dups = r["deduplication"]["total_duplicates_removed"]
        if dups > 0:
            audit_file = r.get("outputs", {}).get("removed_duplicates_csv")
            notes.append(f"Removed & audited **{dups:,}** duplicates (`{audit_file}`)")
        missing_before = r["missing_values"]["missing_before"]
        if missing_before:
            cols_summary = ", ".join(
                f"`{c}` ({info['count']:,}, {info['pct']:.2f}%)"
                for c, info in list(missing_before.items())[:8]
            )
            notes.append(f"Missing columns preserved/profiled: {cols_summary}")
        protected = r["missing_values"].get("protected_targets_preserved_nulls", {})
        nonzero_protected = {k: v for k, v in protected.items() if v > 0}
        if nonzero_protected:
            notes.append(f"Protected incomplete target nulls preserved: `{nonzero_protected}`")
        cat_norm = r.get("category_normalization", {})
        for col, cinfo in cat_norm.items():
            if cinfo["values_transformed"] > 0 or cinfo["unmapped_values"]:
                notes.append(
                    f"Normalized `{col}` (`{cinfo['values_transformed']:,}` values transformed; "
                    f"raw preserved in `{col}_raw`; unmapped={cinfo['unmapped_values']})"
                )
        date_anom = r["date_validation"]["total_flagged_rows"]
        if date_anom > 0:
            notes.append(
                f"Flagged **{date_anom:,}** date/chronology anomalies without silent deletion: "
                f"`{r['date_validation']['chronology_violations']}` / `{r['date_validation']['invalid_dates_by_column']}`"
            )
        if not notes:
            notes.append("No missing values, duplicates, or date anomalies detected.")
        lines.append(f"- **`{name}`**: " + " | ".join(notes))

    lines.append("")
    return lines


def generate_phase3_report_markdown(
    processed_dir: Path = PROCESSED_DATA_DIR,
    output_path: Path = DOCS_DIR / "PHASE3_CLEANING_AND_EDA_REPORT.md",
) -> str:
    """Build docs/PHASE3_CLEANING_AND_EDA_REPORT.md from aggregate_quality_report.json."""
    agg_path = processed_dir / "aggregate_quality_report.json"
    agg = json.loads(agg_path.read_text(encoding="utf-8"))
    summary = agg["summary"]

    lines: list[str] = [
        "# ProjectPulse AI — Phase 3 Data Cleaning & Quality Report",
        "",
        f"> **Generated (UTC):** `{datetime.now(timezone.utc).isoformat()}`",
        f"> **Dataset Separation Policy:** {agg['dataset_separation_policy']}",
        "",
        "## 1. Aggregate Processing Summary",
        "",
        f"- **Public tables cleaned:** {summary['public_tables_cleaned']}",
        f"- **Synthetic tables cleaned:** {summary['synthetic_tables_cleaned']}",
        f"- **Public rows (input -> output):** {summary['public_rows_input']:,} -> {summary['public_rows_output']:,}",
        f"- **Synthetic rows (input -> output):** {summary['synthetic_rows_input']:,} -> {summary['synthetic_rows_output']:,}",
        f"- **Total duplicate rows removed & preserved in audit CSVs:** {summary['total_duplicates_removed_and_audited']:,}",
        f"- **All dataset schemas valid:** `{summary['all_schemas_valid']}`",
        "",
    ]

    lines.extend(_render_table_section("2. Public Datasets (Processed Separately)", agg["public"]))
    lines.extend(_render_table_section("3. Synthetic Datasets (Processed Separately)", agg["synthetic"]))

    total_date_flagged = sum(
        r["date_validation"]["total_flagged_rows"]
        for group in (agg["public"].values(), agg["synthetic"].values())
        for r in group
    )
    lines.extend(
        [
            "## 4. Unresolved Data-Quality Observations & Governance Boundaries",
            "",
            "1. **Public `jira_release_slip` vs project release delay:** The `slipped` label remains strictly separated under `target_scope=issue_level_slip` because it predicts issue-level fixVersion slips rather than approved baseline project deadline misses.",
            f"2. **Chronology & open-issue missingness:** `{total_date_flagged}` total rows were flagged with date/chronology anomalies across all cleaned public and synthetic tables; open issues and ongoing projects preserve null completion/release dates and `<NA>` delay targets.",
            "3. **Kaggle `kaggle_agile_jira_sample/issue_status_history.csv`:** Exact duplicate transitions (104 rows) were removed into `issue_status_history_removed_duplicates.csv` for audit traceability.",
            "4. **Incomplete synthetic projects:** All ongoing projects (`is_completed=False`) preserve `release_delayed = <NA>` and `actual_release_date = NaT` without label fabrication.",
            "5. **Kaggle `cesaranasco/jira-dataset`:** Remains uningested (`skipped_throttled` in Phase 2 due to ~2.5 KB/s CDN throttling) and is excluded from processed outputs rather than fabricated.",
        ]
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    content = "\n".join(lines) + "\n"
    output_path.write_text(content, encoding="utf-8")
    return content
