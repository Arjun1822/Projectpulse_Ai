# ProjectPulse AI — Phase 3 Data Cleaning & Quality Report

> **Generated (UTC):** `2026-11-28T05:41:08.986851+00:00`
> **Dataset Separation Policy:** Public Jira datasets and Synthetic project datasets are cleaned and exported into distinct directories (processed/public vs processed/synthetic) with explicit data_origin, is_synthetic, source_license, and target_scope metadata.

## 1. Aggregate Processing Summary

- **Public tables cleaned:** 19
- **Synthetic tables cleaned:** 8
- **Public rows (input -> output):** 293,765 -> 293,661
- **Synthetic rows (input -> output):** 210,214 -> 210,214
- **Total duplicate rows removed & preserved in audit CSVs:** 104
- **All dataset schemas valid:** `True`

## 2. Public Datasets (Processed Separately)

| Dataset | License | Target Scope | Schema Valid | Rows In | Rows Out | Duplicates Audited | Date Anomalies Flagged |
| :--- | :--- | :--- | :---: | ---: | ---: | ---: | ---: |
| `jira_release_slip_k14_train` | `CC BY 4.0` | `issue_level_slip` | `True` | 93,646 | 93,646 | 0 | 0 |
| `jira_release_slip_k14_test` | `CC BY 4.0` | `issue_level_slip` | `True` | 41,648 | 41,648 | 0 | 0 |
| `jira_release_slip_k28_train` | `CC BY 4.0` | `issue_level_slip` | `True` | 98,260 | 98,260 | 0 | 0 |
| `jira_release_slip_k28_test` | `CC BY 4.0` | `issue_level_slip` | `True` | 46,216 | 46,216 | 0 | 0 |
| `jira_release_readiness_k14_train` | `CC BY 4.0` | `release_issue_slip_share` | `True` | 1,656 | 1,656 | 0 | 0 |
| `jira_release_readiness_k14_test` | `CC BY 4.0` | `release_issue_slip_share` | `True` | 711 | 711 | 0 | 0 |
| `jira_release_readiness_k28_train` | `CC BY 4.0` | `release_issue_slip_share` | `True` | 1,700 | 1,700 | 0 | 0 |
| `jira_release_readiness_k28_test` | `CC BY 4.0` | `release_issue_slip_share` | `True` | 729 | 729 | 0 | 0 |
| `jira_sprint_delivery_train` | `CC BY 4.0` | `sprint_delivery_rate` | `True` | 3,581 | 3,581 | 0 | 0 |
| `jira_sprint_delivery_test` | `CC BY 4.0` | `sprint_delivery_rate` | `True` | 1,536 | 1,536 | 0 | 0 |
| `kaggle_agile_projects` | `CC0: Public Domain` | `agile_workflow_sample` | `True` | 2 | 2 | 0 | 0 |
| `kaggle_agile_releases` | `CC0: Public Domain` | `agile_workflow_sample` | `True` | 8 | 8 | 0 | 0 |
| `kaggle_agile_sprints` | `CC0: Public Domain` | `agile_workflow_sample` | `True` | 104 | 104 | 0 | 0 |
| `kaggle_agile_issues` | `CC0: Public Domain` | `agile_workflow_sample` | `True` | 500 | 500 | 0 | 0 |
| `kaggle_agile_issue_status_history` | `CC0: Public Domain` | `agile_workflow_sample` | `True` | 3,152 | 3,048 | 104 | 0 |
| `kaggle_agile_epics` | `CC0: Public Domain` | `agile_workflow_sample` | `True` | 50 | 50 | 0 | 0 |
| `kaggle_agile_release_issues` | `CC0: Public Domain` | `agile_workflow_sample` | `True` | 244 | 244 | 0 | 0 |
| `kaggle_agile_teams` | `CC0: Public Domain` | `agile_workflow_sample` | `True` | 4 | 4 | 0 | 0 |
| `kaggle_agile_team_members` | `CC0: Public Domain` | `agile_workflow_sample` | `True` | 18 | 18 | 0 | 0 |

### Detailed Quality Findings

- **`jira_release_slip_k14_train`**: No missing values, duplicates, or date anomalies detected.
- **`jira_release_slip_k14_test`**: No missing values, duplicates, or date anomalies detected.
- **`jira_release_slip_k28_train`**: No missing values, duplicates, or date anomalies detected.
- **`jira_release_slip_k28_test`**: No missing values, duplicates, or date anomalies detected.
- **`jira_release_readiness_k14_train`**: No missing values, duplicates, or date anomalies detected.
- **`jira_release_readiness_k14_test`**: No missing values, duplicates, or date anomalies detected.
- **`jira_release_readiness_k28_train`**: No missing values, duplicates, or date anomalies detected.
- **`jira_release_readiness_k28_test`**: No missing values, duplicates, or date anomalies detected.
- **`jira_sprint_delivery_train`**: No missing values, duplicates, or date anomalies detected.
- **`jira_sprint_delivery_test`**: No missing values, duplicates, or date anomalies detected.
- **`kaggle_agile_projects`**: No missing values, duplicates, or date anomalies detected.
- **`kaggle_agile_releases`**: No missing values, duplicates, or date anomalies detected.
- **`kaggle_agile_sprints`**: No missing values, duplicates, or date anomalies detected.
- **`kaggle_agile_issues`**: Missing columns preserved/profiled: `resolved_at` (85, 17.00%) | Protected incomplete target nulls preserved: `{'resolved_at': 85}` | Normalized `current_status` (`500` values transformed; raw preserved in `current_status_raw`; unmapped=[]) | Normalized `priority` (`500` values transformed; raw preserved in `priority_raw`; unmapped=[]) | Normalized `issue_type` (`500` values transformed; raw preserved in `issue_type_raw`; unmapped=[])
- **`kaggle_agile_issue_status_history`**: Removed & audited **104** duplicates (`machine_learning/datasets/processed/public/kaggle_agile_jira_sample/issue_status_history_removed_duplicates.csv`) | Normalized `status` (`3,048` values transformed; raw preserved in `status_raw`; unmapped=[])
- **`kaggle_agile_epics`**: No missing values, duplicates, or date anomalies detected.
- **`kaggle_agile_release_issues`**: No missing values, duplicates, or date anomalies detected.
- **`kaggle_agile_teams`**: No missing values, duplicates, or date anomalies detected.
- **`kaggle_agile_team_members`**: No missing values, duplicates, or date anomalies detected.

## 3. Synthetic Datasets (Processed Separately)

| Dataset | License | Target Scope | Schema Valid | Rows In | Rows Out | Duplicates Audited | Date Anomalies Flagged |
| :--- | :--- | :--- | :---: | ---: | ---: | ---: | ---: |
| `projects` | `Internal Synthetic (MIT code)` | `project_release_delay` | `True` | 1,200 | 1,200 | 0 | 0 |
| `releases` | `Internal Synthetic (MIT code)` | `project_release_delay` | `True` | 1,200 | 1,200 | 0 | 0 |
| `sprints` | `Internal Synthetic (MIT code)` | `project_release_delay` | `True` | 10,831 | 10,831 | 0 | 0 |
| `resources` | `Internal Synthetic (MIT code)` | `project_release_delay` | `True` | 6,570 | 6,570 | 0 | 0 |
| `tasks` | `Internal Synthetic (MIT code)` | `project_release_delay` | `True` | 39,641 | 39,641 | 0 | 0 |
| `task_dependencies` | `Internal Synthetic (MIT code)` | `project_release_delay` | `True` | 6,258 | 6,258 | 0 | 0 |
| `task_status_history` | `Internal Synthetic (MIT code)` | `project_release_delay` | `True` | 128,787 | 128,787 | 0 | 0 |
| `project_snapshots` | `Internal Synthetic (MIT code)` | `project_release_delay` | `True` | 15,727 | 15,727 | 0 | 0 |

### Detailed Quality Findings

- **`projects`**: Missing columns preserved/profiled: `actual_end_date` (66, 5.50%) | Protected incomplete target nulls preserved: `{'actual_end_date': 66}` | Normalized `status` (`1,134` values transformed; raw preserved in `status_raw`; unmapped=[])
- **`releases`**: Missing columns preserved/profiled: `actual_release_date` (66, 5.50%), `release_delayed` (66, 5.50%) | Protected incomplete target nulls preserved: `{'actual_release_date': 66, 'release_delayed': 66}`
- **`sprints`**: Normalized `status` (`10,831` values transformed; raw preserved in `status_raw`; unmapped=[])
- **`resources`**: Missing columns preserved/profiled: `effective_to` (362, 5.51%) | Protected incomplete target nulls preserved: `{'effective_to': 362}`
- **`tasks`**: Missing columns preserved/profiled: `completed_at` (5,072, 12.79%) | Protected incomplete target nulls preserved: `{'completed_at': 5072}`
- **`task_dependencies`**: Missing columns preserved/profiled: `resolved_at` (674, 10.77%) | Protected incomplete target nulls preserved: `{'resolved_at': 674}`
- **`task_status_history`**: Missing columns preserved/profiled: `from_status` (39,641, 30.78%)
- **`project_snapshots`**: Missing columns preserved/profiled: `release_delayed` (863, 5.49%) | Protected incomplete target nulls preserved: `{'release_delayed': 863}`

## 4. Unresolved Data-Quality Observations & Governance Boundaries

1. **Public `jira_release_slip` vs project release delay:** The `slipped` label remains strictly separated under `target_scope=issue_level_slip` because it predicts issue-level fixVersion slips rather than approved baseline project deadline misses.
2. **Chronology & open-issue missingness:** `0` total rows were flagged with date/chronology anomalies across all cleaned public and synthetic tables; open issues and ongoing projects preserve null completion/release dates and `<NA>` delay targets.
3. **Kaggle `kaggle_agile_jira_sample/issue_status_history.csv`:** Exact duplicate transitions (104 rows) were removed into `issue_status_history_removed_duplicates.csv` for audit traceability.
4. **Incomplete synthetic projects:** All ongoing projects (`is_completed=False`) preserve `release_delayed = <NA>` and `actual_release_date = NaT` without label fabrication.
5. **Kaggle `cesaranasco/jira-dataset`:** Remains uningested (`skipped_throttled` in Phase 2 due to ~2.5 KB/s CDN throttling) and is excluded from processed outputs rather than fabricated.
