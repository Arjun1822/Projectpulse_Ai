# ProjectPulse AI — Architecture & Implementation Checklist

## 1. System Architecture Overview

ProjectPulse AI uses a modular, service-oriented monolithic architecture with clear separation of concerns across the React frontend, FastAPI REST API, ML/SHAP engines, Celery workers, Redis broker, and MySQL 8.0 relational database.

```mermaid
flowchart TB
    UI["React + Vite + Tailwind Frontend"]
    API["FastAPI REST API (/api/v1)"]
    Auth["JWT Auth & Multi-Tenant RBAC"]
    Services["Domain Services (Projects, Tasks, Sprints, Resources, Releases)"]
    ML["ML Inference & Calibration Service"]
    SHAP["SHAP Explainability Service"]
    Alerts["Early Warning & Recommendation Engine"]
    Reports["PDF / CSV / Excel Report Service"]
    Jira["Jira OAuth 2.0 & Sync Service"]
    Celery["Celery Workers & Beat Scheduler"]
    Redis[("Redis Broker & Result Backend")]
    MySQL[("MySQL 8.0 (InnoDB, utf8mb4)")]

    UI --> API
    API --> Auth
    Auth --> Services
    Auth --> ML
    Auth --> Alerts
    Auth --> Reports
    Auth --> Jira
    Services --> MySQL
    ML --> SHAP
    ML --> MySQL
    Alerts --> MySQL
    Reports --> MySQL
    Jira --> Celery
    Alerts --> Celery
    Celery --> Redis
    Celery --> MySQL
```

## 2. Prediction & Early Warning Workflow

```mermaid
flowchart LR
    D["Project & Task Data"] --> V["Schema & Date Validation"]
    V --> S["Point-in-Time Snapshot (Leakage-Free)"]
    S --> F["Feature Engineering (21+ Features)"]
    F --> M["Trained & Calibrated Classifier"]
    M --> P["Delay Probability -> Risk Score (0-100)"]
    P --> X["SHAP Feature Contributions"]
    P --> A["Rule & ML Early Warning Alerts"]
    A --> R["Deterministic Corrective Recommendations"]
    X --> UI["Dashboard, Trend Charts & Reports"]
    R --> UI
```

## 3. Environment & Confirmed Technology Stack

| Layer | Technology | Version / Status |
| :--- | :--- | :--- |
| Python Runtime | CPython (via `.venv` + `uv 0.13.7`) | `3.12.4` |
| Backend Framework | FastAPI + Uvicorn | `0.165.0` / `0.54.0` |
| Validation & Settings | Pydantic + Pydantic Settings | `2.14.4` / `2.16.3` |
| ORM & Migrations | SQLAlchemy + Alembic | `2.0.58` / `1.20.1` |
| MySQL Driver | PyMySQL + Cryptography | `1.2.4` / `44.0.3` |
| Frontend Runtime | Node.js + npm | `22.15.0` / `10.9.2` |
| Frontend Stack | React + TypeScript + Vite + Tailwind CSS | `18.3.1` / `5.9.3` / `6.4.6` / `3.4.19` |
| UI, Charts & Forms | Recharts + React Router + Axios + React Hook Form + Zod + Lucide | `2.15.4` / `6.30.6` / `1.21.1` / `7.92.0` / `3.25.76` / `0.468.0` |
| Database | MySQL Community Server (InnoDB) | `8.0.43` (active on `127.0.0.1:3306`; `projectpulse_ai` schema provisioned & verified) |
| Containers | Docker + Docker Compose | `29.9.2` / `v5.6.1` (daemon stopped on host; needed for Phase 14) |
| Broker (Phase 9+) | Redis | Not yet running locally (needed in Phase 9 for Celery) |
| Testing | Pytest + HTTPX + Vitest + React Testing Library | `8.4.2` / `0.29.0` / `2.1.9` / `16.x` |

## 4. Phase-by-Phase Implementation Checklist

### Phase 1: Repository and Architecture Foundation
- [x] Inspect development environment and available tools
- [x] Initialize Git repository and complete directory structure (`frontend/`, `backend/`, `machine_learning/`, `tests/`, `docs/`, `scripts/`, `docker/`)
- [x] Configure `.gitignore`, `.env.example`, and local `.env`
- [x] Create Python 3.12 `.venv` and pin Phase 1 backend dependencies
- [x] Implement FastAPI application skeleton (`app/main.py`, `app/core/config.py`, `app/core/logging.py`, `/api/v1/health`, `/api/v1/health/db`)
- [x] Configure SQLAlchemy 2.x Base, engine builder, session dependency (`get_db`), and Alembic migration environment (validated via offline SQL mode and online `alembic current`)
- [x] Create React + Vite + TypeScript + Tailwind frontend scaffold (`frontend/node_modules` installed, `npm run build` passing)
- [x] Validate Phase 1 backend unit/integration tests (`pytest`) and frontend tests (`npm test`)
- [x] Provision `projectpulse_ai` MySQL 8.0.43 database (`scripts/ensure_db.py`) and verify live connectivity (`scripts/check_db.py` `connected: true`, `/api/v1/health/db` HTTP 200)

### Phase 2: Public Dataset Inspection & Synthetic Data Generation
- [x] Download and inspect public Jira datasets (`ma-pmo/jira-release-slip`, `ma-pmo/jira-release-readiness`, `ma-pmo/jira-sprint-delivery`, `kaggle_agile_jira_sample`) and verify provenance/licenses (`CC BY 4.0`, `CC0`)
- [x] Verify HRIS Jira dataset public availability across Hugging Face, Kaggle, Zenodo, and GitHub (no standalone public dataset exists; `0` HRIS token matches in downloaded Jira tables — documented transparently)
- [x] Measure missing values, duplicates, schemas, and target label validity (`machine_learning/datasets/raw/inspection_report.json`)
- [x] Build configurable synthetic software project generator (`machine_learning/ingestion/synthetic_generator.py`) covering 6 project types, 10 scenarios, and strict point-in-time snapshot replay
- [x] Generate reproducible synthetic datasets (`seed=42`: `1,200` projects, `15,727` snapshots, `39,641` tasks, `6,570` resources) and pass relational/temporal/origin/causality quality audit (`quality_audit.py` `overall_passed=True`)
- [x] Publish `docs/PHASE2_EDA_REPORT.md` and `docs/DATASET_DOCUMENTATION.md`

### Phase 3: Data Cleaning & Exploratory Data Analysis
- [x] Implement reusable cleaning pipeline (`schema_validator.py`, `normalizer.py`, `cleaner.py`, `pipeline.py`) covering schema validation, deduplication with removed-record audit trail, non-fabricating missing-value handling, category normalization (`<col>_raw` preserved), UTC date parsing, and anomaly flagging
- [x] Execute pipeline across all 19 public tables (`293,765 -> 293,661`, auditing 104 Kaggle exact duplicates) and 8 synthetic tables (`210,214 -> 210,214`), exporting CSV + Parquet + JSON reports + `docs/PHASE3_CLEANING_AND_EDA_REPORT.md`

### Phase 4: Feature Engineering & Snapshot Creation
- [ ] Implement point-in-time historical snapshot builder with strict leakage prevention
- [ ] Implement all 21 required project-level features and feature unit tests

### Phase 5: ML Model Development & Evaluation
- [ ] Train & compare Logistic Regression, Decision Tree, Random Forest, and HistGradientBoosting classifiers
- [ ] Apply project-grouped time-aware validation, holdout evaluation, and probability calibration
- [ ] Build model registry (`candidate`, `approved`, `retired`) and rollback support

### Phase 6: SHAP Explainability & Risk Scoring
- [ ] Integrate SHAP explainer producing positive/negative contributors and non-causal explanations
- [ ] Implement configurable 0–100 RiskScore engine (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`)

### Phase 7: FastAPI & MySQL Backend (Full Schema)
- [x] Define all 24 relational InnoDB ORM tables across `backend/app/models/rbac.py`, `project.py`, and `risk.py` (`organizations`, `users`, `roles`, `permissions`, `role_permissions`, `organization_members`, `project_memberships`, `refresh_tokens`, `password_reset_tokens`, `audit_logs`, `projects`, `releases`, `sprints`, `resources`, `tasks`, `task_dependencies`, `task_status_history`, `project_snapshots`, `predictions`, `risk_factors`, `alerts`, `recommendations`, `integrations`, `notification_preferences`) and apply Alembic migration `883c11b0b651` to live MySQL 8.0.43 (`projectpulse_ai`)

### Phase 8: Authentication & Authorization
- [x] Implement bcrypt password hashing, JWT access/refresh tokens with SHA-256 hash persistence and single-use rotation/revocation, password reset flow, 6 canonical roles & 26 granular permissions, tenant isolation (`get_org_context`), project scoping (`get_authorized_project`), anti-privilege-escalation boundaries, and immutable `audit_logs`
- [x] Publish `docs/RBAC_PERMISSION_MATRIX.md` and `docs/AUTHENTICATION_AND_SECURITY.md`

### Phase 9: Prediction API & Alert Engine
- [x] Implement baseline heuristic risk scoring service (`baseline-heuristic-0.1.0`, `is_ml_model=False`), early warning alert generation with deduplication & acknowledgement/resolution workflow, deterministic recommendations, and notification preferences API
- [ ] Replace baseline heuristic scoring with Phase 5–6 trained/calibrated ML models + SHAP explainer and integrate Celery/Redis asynchronous background scheduling

### Phase 10: React Frontend
- [x] Build complete multi-tenant React + Vite + TypeScript + Tailwind + TanStack Query + React Hook Form + Zod + Recharts SaaS application covering auth pages, responsive AppShell with permission-filtered navigation, org switcher, dark/light mode, explicit Demo Mode, and all domain & RBAC administration screens
- [x] Publish `docs/FRONTEND_IMPLEMENTATION.md`

### Phase 11: Jira Integration
- [x] Implement Jira Cloud metadata connection settings & dry-run validation UI/API (`/integrations/jira/connect`, `/integrations/jira/sync`)
- [ ] Connect live Atlassian OAuth 2.0 secrets and background Celery sync pull pipeline

### Phase 12: Reporting & What-If Simulation
- [x] Implement downloadable CSV & JSON risk report export (with audit logging), printable report summary view, and hypothetical baseline What-If risk simulator (`/projects/{id}/simulate`)
- [ ] Add dedicated PDF & Excel (.xlsx) binary export generators backed by trained ML forecasts

### Phase 13: Security, Testing & Performance Validation
- [ ] Execute full backend unit/integration suite, frontend unit tests, and Playwright E2E end-to-end verification

### Phase 14: Docker Deployment & Documentation
- [ ] Build Dockerfiles, `docker-compose.yml` (frontend, backend, MySQL, Redis, Celery worker/beat, Nginx), GitHub Actions CI/CD, backup/restore scripts, and complete documentation suite
