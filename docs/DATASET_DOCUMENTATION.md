# ProjectPulse AI — Dataset Documentation & Data Strategy

> **Last Updated (UTC):** `2026-11-28`  
> **Related Report:** [PHASE2_EDA_REPORT.md](PHASE2_EDA_REPORT.md)

---

## 1. Three-Source Data Strategy & Provenance Boundaries

ProjectPulse AI strictly separates datasets by origin via `data_origin` (`public`, `synthetic`, `production`) and `is_synthetic`:

1. **Public Datasets (`machine_learning/datasets/raw/`)**: Used to inspect real Jira issue schemas, status transitions, sprint dynamics, and issue-slippage distributions. Never merged blindly with incompatible target definitions.
2. **Synthetic Datasets (`machine_learning/datasets/synthetic/`)**: Generated via deterministic event-history simulation (`seed=42`, `1,200` projects, `15,689` snapshots, `39,519` tasks, `6,640` resources) with strict point-in-time replay. **Disclaimer:** Synthetic metrics validate pipeline mechanics and baseline engineering, not real-world predictive accuracy.
3. **Production Datasets (Phases 7–11)**: Organization-scoped data ingested via CSV, Excel, manual project/task workflows, and authorized Jira OAuth 2.0 synchronization stored in MySQL 8.0 (`projectpulse_ai`).

---

## 2. Public Datasets Catalog

| Dataset Key | Source & Upstream Origin | Version / Ref | License | Download Status | Records Inspected |
| :--- | :--- | :--- | :--- | :--- | ---: |
| `jira_release_slip` | [ma-pmo/jira-release-slip](https://huggingface.co/datasets/ma-pmo/jira-release-slip) (derived from *The Public Jira Dataset*, Zenodo v7, DOI `10.5281/zenodo.15719919`) | `b962a6c136cf` | `CC BY 4.0` (data) | Downloaded | 279,770 (`k14` + `k28` train/test) |
| `jira_release_readiness` | [ma-pmo/jira-release-readiness](https://huggingface.co/datasets/ma-pmo/jira-release-readiness) (same Zenodo v7 upstream) | `bf85af7a1e1a` | `CC BY 4.0` (data) | Downloaded | 4,796 (`k14` + `k28` train/test) |
| `jira_sprint_delivery` | [ma-pmo/jira-sprint-delivery](https://huggingface.co/datasets/ma-pmo/jira-sprint-delivery) (same Zenodo v7 upstream) | `8505ea4990d4` | `CC BY 4.0` (data) | Downloaded | 5,117 (`sprints` train/test) |
| `kaggle_agile_jira_sample` | [chadwambles/sample-jira-data-for-agile-analysis](https://www.kaggle.com/datasets/chadwambles/sample-jira-data-for-agile-analysis) | `kaggle-v1` | `CC0: Public Domain` | Downloaded | 4,082 (9 CSV tables) |
| `kaggle_jira_public` | [cesaranasco/jira-dataset](https://www.kaggle.com/datasets/cesaranasco/jira-dataset) | `kaggle-v1` | `Apache 2.0` | `skipped_throttled` | 0 (25.4 MB archive throttled to ~2.5 KB/s from Kaggle CDN) |

### 2.1 HRIS Jira Project Dataset Verification

Searches executed against Hugging Face, Kaggle, Zenodo, and GitHub APIs did **not** locate any publicly available standalone dataset titled *"HRIS Jira Project Dataset"*. Automated token scans (`\bhris\b`) across all 293,765 downloaded public rows also returned `0` matches. Corporate HRIS-linked Jira datasets generally remain non-public due to employee PII constraints. ProjectPulse AI models team capacity and resource allocations cleanly through the synthetic generator and production/CSV adapters rather than fabricating an external HRIS dataset.

### 2.2 Public Dataset Schema & Target Suitability Assessment

- **`jira_release_slip`**: 44 columns (`release_id`, `collection`, `project`, `release_name`, `release_date`, `k`, `issue_key`, `started`, `in_review`, `priority`, `bug`, `feature`, ..., `slipped`).
  - Missing values: `0.00%` across all 44 columns; `0` duplicate rows.
  - Label (`slipped`): Issue-level (`0.744–0.829` positive mean across splits), indicating whether an individual issue missed a fixVersion — **not** whether an overall project release missed an approved baseline deadline.
- **`jira_release_readiness`**: 46 columns aggregating issue status shares, blocker shares, age, and reschedules per release (`slipped`, `slip_rate`, `mostly_slipped`).
  - Missing values: `0.00%`; `0` duplicate rows.
  - Limitation: As noted in upstream `ma-pmo` provenance, Jira's `release_date` can reflect actual release completion rather than an immutable approved baseline deadline, and capacity/budget metrics are unavailable.
- **`jira_sprint_delivery`**: 25 columns across 5,117 sprints (`0.00%` missing values, `0` duplicates). Useful for calibrating sprint completion rates.
- **`kaggle_agile_jira_sample`**: 9 relational CSV tables (`projects`, `releases`, `release_issues`, `sprints`, `issues`, `issue_status_history`, `teams`, `team_members`, `epics`).
  - Quality findings measured directly: `issues.csv` has `17.00%` missing `resolved_at` (expected for open issues), and `issue_status_history.csv` contains **104 exact duplicate rows** out of 3,152 rows — validating the need for Phase 3 deduplication rules.

---

## 3. Synthetic Dataset Schema & Generation Design

Generated reproducibly via:
```powershell
.\.venv\Scripts\python.exe scripts\generate_synthetic_data.py --seed 42 --num-projects 1200
.\.venv\Scripts\python.exe scripts\generate_phase2_reports.py
```

### 3.1 Tables Generated (`machine_learning/datasets/synthetic/`)

| Table | Rows (Seed 42) | Primary Key | Key Foreign Keys |
| :--- | ---: | :--- | :--- |
| `projects` | 1,200 | `project_id` | `organization_id` |
| `releases` | 1,200 | `release_id` | `project_id`, `organization_id` |
| `sprints` | 10,831 | `sprint_id` | `project_id`, `organization_id` |
| `resources` | 6,570 | `resource_id` | `project_id`, `organization_id` |
| `tasks` | 39,641 | `task_id` | `project_id`, `sprint_id`, `assignee_resource_id` |
| `task_dependencies` | 6,258 | `dependency_id` | `project_id`, `blocking_task_id`, `blocked_task_id` |
| `task_status_history` | 128,787 | `history_id` | `task_id`, `project_id` |
| `project_snapshots` | 15,727 | `snapshot_id` | `project_id`, `release_id` |

### 3.2 Target Definition & Leakage Prevention

- **Target (`release_delayed`)**: `1` when `actual_release_date > baseline_deadline + tolerance_days`, `0` when on time.
- **Incomplete Projects (`is_completed = False`, 66 projects)**: `actual_release_date` and `release_delayed` remain `<NA>` (never defaulted to `0` or `1`).
- **Point-in-Time Snapshot Replay**: Every row in `project_snapshots` at `snapshot_timestamp = T` is computed exclusively from tasks, status transitions, dependencies, sprints, and reassignments occurring at timestamp `<= T` (`_compute_project_snapshot_row`), preventing future-data leakage.
- **Causal Dependency Integrity**: Verified `0` dependencies with `resolved_at < created_at`, `0` blocked tasks completing before their blocking task, and `0` reopen-count mismatches against `task_status_history`.

---

## 4. Phase 3 Processed Datasets (`machine_learning/datasets/processed/`)

Cleaned exports (CSV + Parquet + per-table `*_cleaning_report.json` + [aggregate_quality_report.json](file:///c:/Users/aduva/OneDrive/Desktop/projectTracker/machine_learning/datasets/processed/aggregate_quality_report.json)) are generated reproducibly via:
```powershell
.\.venv\Scripts\python.exe scripts\run_phase3_cleaning.py
```

- **Public cleaned tables:** 19 tables (`293,765` input rows -> `293,661` cleaned rows under `processed/public/`), with **104** exact duplicate rows preserved for audit in `issue_status_history_removed_duplicates.csv`.
- **Synthetic cleaned tables:** 8 tables (`210,214` input rows -> `210,214` cleaned rows under `processed/synthetic/`).
- See [PHASE3_CLEANING_AND_EDA_REPORT.md](PHASE3_CLEANING_AND_EDA_REPORT.md) for full column-level missingness, category normalization, and date validation results.

---

## 5. Machine Learning Readiness Gate

Per Phase 3 governance:
- **Do not train final ML models until Phase 4 leakage-free feature engineering pipelines are validated.**
- **Note on Backend Schema:** The FastAPI backend currently contains only health/session scaffolding (`Base`, `engine`, `get_db`) and **no SQLAlchemy ORM table classes or Alembic revision migrations yet**; full 20-table relational modeling is scheduled for **Phase 7**.
