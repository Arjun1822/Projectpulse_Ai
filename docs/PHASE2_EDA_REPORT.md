# ProjectPulse AI — Phase 2 Exploratory Data Analysis (EDA) Report

> **Generated (UTC):** `2026-11-28T05:35:57.259516+00:00`
> **Scope:** Factual schema, missingness, duplicate, target-label, and distribution analysis across downloaded public Jira datasets and generated synthetic datasets.

---

## 1. Public Datasets Inventory & Provenance

**HRIS Jira Project Dataset Search Outcome:** No standalone public dataset titled 'HRIS Jira Project Dataset' was found on Hugging Face, Kaggle, Zenodo, or GitHub during Phase 2 inspection (corporate HRIS+Jira records typically remain private due to employee PII). Public Jira release/sprint datasets and Kaggle agile Jira exports are downloaded below and inspected for HRIS presence.

| Dataset Key | Title | License | Version / Ref | Download Status | Total Rows | Source URL |
| :--- | :--- | :--- | :--- | :--- | ---: | :--- |
| `jira_release_readiness` | MA-PMO Jira Release Readiness Dataset | `CC BY 4.0` | `bf85af7a1e1a` | `downloaded` | 4,796 | https://huggingface.co/datasets/ma-pmo/jira-release-readiness |
| `jira_release_slip` | MA-PMO Jira Release Slip Dataset | `CC BY 4.0` | `b962a6c136cf` | `downloaded` | 279,770 | https://huggingface.co/datasets/ma-pmo/jira-release-slip |
| `jira_sprint_delivery` | MA-PMO Jira Sprint Delivery Dataset | `CC BY 4.0` | `8505ea4990d4` | `downloaded` | 5,117 | https://huggingface.co/datasets/ma-pmo/jira-sprint-delivery |
| `kaggle_agile_jira_sample` | Sample Jira Data for Agile Analysis (Kaggle) | `CC0: Public Domain` | `kaggle-v1` | `downloaded` | 4,082 | https://www.kaggle.com/datasets/chadwambles/sample-jira-data-for-agile-analysis |
| `kaggle_jira_public` | Jira Dataset Public (Kaggle - cesaranasco) | `Apache 2.0` | `kaggle-v1` | `skipped_throttled` | 0 | https://www.kaggle.com/datasets/cesaranasco/jira-dataset |

## 2. Public Dataset File-Level Schema, Missingness & Duplicates

### 2.1 `jira_release_readiness`

| File | Rows | Columns | Exact Duplicate Rows | HRIS Token Matches |
| :--- | ---: | ---: | ---: | :--- |
| `k14/test.parquet` | 711 | 46 | 0 | 0 |
| `k14/train.parquet` | 1,656 | 46 | 0 | 0 |
| `k28/test.parquet` | 729 | 46 | 0 | 0 |
| `k28/train.parquet` | 1,700 | 46 | 0 | 0 |

- **k14/test.parquet missing columns:** None (0.00% across all 46 columns)
- **k14/test.parquet target `slipped`:** non_null=711, mean=48.566807, min=0.0, max=429.0
- **k14/train.parquet missing columns:** None (0.00% across all 46 columns)
- **k14/train.parquet target `slipped`:** non_null=1,656, mean=44.360507, min=0.0, max=438.0
- **k28/test.parquet missing columns:** None (0.00% across all 46 columns)
- **k28/test.parquet target `slipped`:** non_null=729, mean=49.595336, min=0.0, max=638.0
- **k28/train.parquet missing columns:** None (0.00% across all 46 columns)
- **k28/train.parquet target `slipped`:** non_null=1,700, mean=43.021176, min=0.0, max=434.0

### 2.2 `jira_release_slip`

| File | Rows | Columns | Exact Duplicate Rows | HRIS Token Matches |
| :--- | ---: | ---: | ---: | :--- |
| `k14/test.parquet` | 41,648 | 44 | 0 | 0 |
| `k14/train.parquet` | 93,646 | 44 | 0 | 0 |
| `k28/test.parquet` | 46,216 | 44 | 0 | 0 |
| `k28/train.parquet` | 98,260 | 44 | 0 | 0 |

- **k14/test.parquet missing columns:** None (0.00% across all 44 columns)
- **k14/test.parquet target `slipped`:** non_null=41,648, mean=0.829115, min=0.0, max=1.0
- **k14/train.parquet missing columns:** None (0.00% across all 44 columns)
- **k14/train.parquet target `slipped`:** non_null=93,646, mean=0.784454, min=0.0, max=1.0
- **k28/test.parquet missing columns:** None (0.00% across all 44 columns)
- **k28/test.parquet target `slipped`:** non_null=46,216, mean=0.782305, min=0.0, max=1.0
- **k28/train.parquet missing columns:** None (0.00% across all 44 columns)
- **k28/train.parquet target `slipped`:** non_null=98,260, mean=0.744311, min=0.0, max=1.0

### 2.3 `jira_sprint_delivery`

| File | Rows | Columns | Exact Duplicate Rows | HRIS Token Matches |
| :--- | ---: | ---: | ---: | :--- |
| `sprints/test.parquet` | 1,536 | 25 | 0 | 0 |
| `sprints/train.parquet` | 3,581 | 25 | 0 | 0 |

- **sprints/test.parquet missing columns:** None (0.00% across all 25 columns)
- **sprints/train.parquet missing columns:** None (0.00% across all 25 columns)

### 2.4 `kaggle_agile_jira_sample`

| File | Rows | Columns | Exact Duplicate Rows | HRIS Token Matches |
| :--- | ---: | ---: | ---: | :--- |
| `epics.csv` | 50 | 5 | 0 | 0 |
| `issue_status_history.csv` | 3,152 | 3 | 104 | 0 |
| `issues.csv` | 500 | 14 | 0 | 0 |
| `projects.csv` | 2 | 4 | 0 | 0 |
| `release_issues.csv` | 244 | 2 | 0 | 0 |
| `releases.csv` | 8 | 4 | 0 | 0 |
| `sprints.csv` | 104 | 5 | 0 | 0 |
| `team_members.csv` | 18 | 4 | 0 | 0 |
| `teams.csv` | 4 | 4 | 0 | 0 |

- **epics.csv missing columns:** None (0.00% across all 5 columns)
- **issue_status_history.csv missing columns:** None (0.00% across all 3 columns)
- **issue_status_history.csv column `status`:** non_null=3,152, unique=8
- **issues.csv missing columns (top):** `resolved_at` (17.00%)
- **projects.csv missing columns:** None (0.00% across all 4 columns)
- **release_issues.csv missing columns:** None (0.00% across all 2 columns)
- **releases.csv missing columns:** None (0.00% across all 4 columns)
- **sprints.csv missing columns:** None (0.00% across all 5 columns)
- **team_members.csv missing columns:** None (0.00% across all 4 columns)
- **teams.csv missing columns:** None (0.00% across all 4 columns)

### 2.5 `kaggle_jira_public`

**Inspection Errors:**
- `25.4 MB archive throttled to ~2.5 KB/s from Kaggle CDN during Phase 2 download; pass include_large_optional=True to retry.`

_No tabular files were inspected for this entry._

## 3. Target Label & Leakage Analysis (Public vs ProjectPulse AI Objective)

1. **Issue-level vs Release-level mismatch in `ma-pmo/jira-release-slip`:** Each row is an individual open Jira issue at T-14 or T-28 days before release, and the target (`slipped`) indicates whether that *issue* slipped out of its fixVersion — NOT whether the overall software project missed an approved baseline release deadline.
2. **Release-level metrics in `ma-pmo/jira-release-readiness`:** Each row is one release, measuring `slip_share` (fraction of open issues that slipped). Crucially, as documented in `ma-pmo` provenance, Jira's `releaseDate` field is frequently updated in place and may reflect actual release completion rather than the original approved baseline deadline, and capacity/budget/assignee workload features are absent.
3. **Kaggle Agile/Jira exports:** Useful for issue schema inspection (`Status`, `Issue Type`, `Priority`, `Story Points`, `Sprint`), but lack approved baseline release deadlines vs actual delivery timestamps across historical snapshots.
4. **Conclusion:** Public Jira datasets are valuable for validating realistic Jira issue categories, slippage dynamics, and domain feature distributions, **not** as drop-in ground truth for ProjectPulse AI's corporate baseline-deadline delay target (`actual_release_date > baseline_deadline + tolerance_days`). Combining inspected public Jira schemas with the leakage-free synthetic generator (and future production/Jira OAuth ingestion) keeps target semantics consistent without fabricating labels.

---

## 4. Synthetic Dataset Statistics & Quality Audit

> **Disclaimer:** All records in this directory are synthetically generated for schema validation, feature-pipeline verification, and baseline engineering tests. Synthetic-data metrics must NOT be presented as proof of real-world predictive accuracy.

| Table | Row Count | Origin Tag Verified | Duplicate Primary Keys |
| :--- | ---: | :--- | ---: |
| `projects` | 1,200 | `True` | 0 |
| `releases` | 1,200 | `True` | 0 |
| `sprints` | 10,831 | `True` | 0 |
| `resources` | 6,570 | `True` | 0 |
| `tasks` | 39,641 | `True` | 0 |
| `task_dependencies` | 6,258 | `True` | 0 |
| `task_status_history` | 128,787 | `True` | 0 |
| `project_snapshots` | 15,727 | `True` | 0 |

### 4.1 Volume Thresholds & Integrity Audit

- `projects >= 1,000`: **True** (1,200)
- `project_snapshots >= 10,000`: **True** (15,727)
- `tasks >= 30,000`: **True** (39,641)
- `resources >= 5,000`: **True** (6,570)
- **Overall relational, temporal, origin & key audit passed:** `True`

### 4.2 Synthetic Target & Scenario Distribution

- Completed projects: **1,134**; Incomplete (ongoing, `release_delayed = <NA>`): **66**

| `release_delayed` (Releases) | Project Count |
| :--- | ---: |
| `1` | 660 |
| `0` | 474 |
| `<NA>` | 66 |

| Execution Scenario | Projects |
| :--- | ---: |
| `on_time` | 309 |
| `delayed` | 165 |
| `sprint_slippage` | 110 |
| `increasing_overdue_tasks` | 105 |
| `resource_shortage` | 102 |
| `scope_creep` | 100 |
| `blocked_dependencies` | 99 |
| `recovery_after_intervention` | 91 |
| `quality_issues` | 75 |
| `budget_overrun` | 44 |

| Project Type | Projects |
| :--- | ---: |
| `web_app` | 225 |
| `enterprise_software` | 208 |
| `api_service` | 205 |
| `maintenance` | 196 |
| `mobile_app` | 189 |
| `agile_software` | 177 |

### 4.3 Snapshot Feature Means by Outcome (Completed Synthetic Projects Only)

| Feature | On-Time (`release_delayed=0`) Mean | Delayed (`release_delayed=1`) Mean | Overall Std |
| :--- | ---: | ---: | ---: |
| `planned_progress` | 50.4486 | 58.9317 | 31.1392 |
| `actual_progress` | 48.5077 | 44.6903 | 30.5930 |
| `progress_deviation` | -1.9409 | -14.2413 | 10.3111 |
| `completion_rate` | 0.4841 | 0.4460 | 0.3020 |
| `overdue_task_ratio` | 0.0219 | 0.1126 | 0.0782 |
| `blocked_task_ratio` | 0.0686 | 0.0812 | 0.0596 |
| `critical_open_tasks` | 2.2791 | 2.3587 | 1.8963 |
| `scope_change_count` | 1.5399 | 1.6368 | 2.1290 |
| `team_capacity_ratio` | 1.4025 | 1.0434 | 0.5851 |
| `sprint_completion_rate` | 0.7491 | 0.6140 | 0.2512 |
| `task_reopen_rate` | 0.0335 | 0.0434 | 0.0536 |
| `defect_density` | 0.1424 | 0.1546 | 0.0896 |
