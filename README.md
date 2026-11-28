# ProjectPulse AI

**Project Delay Risk Predictor & Early Warning System**

ProjectPulse AI is a multi-tenant software project monitoring platform built with React, TypeScript, FastAPI, SQLAlchemy, Alembic, and MySQL 8.0. It tracks organizations, projects, tasks, sprints, resources, baseline delay risk scores, early-warning alerts, corrective recommendations, what-if simulations, downloadable CSV/JSON reports, audit logs, and 6-role RBAC enforcement.

> **Current Status:** Application features, MySQL schema migrations, frontend build, and automated backend/frontend test suites are implemented and passing locally (`70` backend Pytest tests passing against isolated SQLite + `TestClient`, `15` mocked frontend Vitest tests passing, and `tsc --noEmit && vite build` exiting `0`).
>
> **Important Implementation Scope:**
> - **Risk Scoring & Predictions:** Risk assessments, dashboard scores, and what-if simulations currently use **deterministic baseline heuristic scoring** (`model_version="baseline-heuristic-0.1.0"`, `is_ml_model=False`) rather than a trained scikit-learn ML or SHAP model (`machine_learning/saved_models/` has no trained model artifacts deployed yet).
> - **Jira Integration:** Provides Jira Cloud connection metadata configuration and **dry-run sync validation** (`DRY_RUN_VALIDATED`); live remote synchronization requires external Atlassian OAuth 2.0 credentials and has not been verified against a live Jira instance.
> - **Async Workers / E2E:** Background Celery/Redis task execution and automated Playwright browser E2E suites (`tests/e2e/`) are not part of the verified local setup.

## Repository Structure

```text
projectTracker/
├── frontend/                   # React 18 + TypeScript + Vite 6 + Tailwind CSS UI
├── backend/                    # FastAPI + SQLAlchemy 2.0 + Alembic + RBAC & baseline risk APIs
├── machine_learning/           # Data ingestion & Phase 2-3 cleaning pipelines (datasets/models gitignored)
├── tests/                      # Pytest unit and integration suites
├── docs/                       # Architecture, dataset, RBAC, security & frontend docs
├── scripts/                    # Database setup, connectivity checks & dev-only workspace seeder
└── docker/                     # Reverse-proxy / container scaffolding placeholders
```

## Prerequisites

- **Python:** `3.12.4` (`uv` or `pip`)
- **Node.js & npm:** `v22.15.0` / `10.9.2`
- **Database:** MySQL `8.0` (InnoDB, `utf8mb4`)

## Local Development Setup & Startup

### 1. Environment Variables

Copy `.env.example` to `.env` (already gitignored) and configure your local values:

```powershell
Copy-Item .env.example .env
```

- **Never commit `.env`, `frontend/.env`, real database passwords, JWT secrets, API keys, or generated private datasets.** `.env.example` contains placeholder values only.
- Leave `DATABASE_URL` commented out unless you want an explicit URI to override the discrete `MYSQL_*` variables.
- Frontend API configuration: [frontend/vite.config.ts](frontend/vite.config.ts) sets `envDir: ".."` (loading variables from the root `.env`) and proxies `/api/*` requests to `http://127.0.0.1:8001`. In [frontend/src/services/api.ts](frontend/src/services/api.ts), `VITE_API_BASE_URL` defaults to `/api/v1` when unset, or points directly to `http://127.0.0.1:8001/api/v1` (which requires `CORS_ORIGINS` to include `http://localhost:5173,http://127.0.0.1:5173`).

### 2. Backend Virtual Environment (Python 3.12)

```powershell
uv venv --python "C:\Users\aduva\AppData\Local\Programs\Python\Python312\python.exe" .venv
uv pip install --python .\.venv\Scripts\python.exe -r backend\requirements-dev.txt
```

### 3. Local MySQL 8.0 Provisioning & Migrations

Ensure MySQL 8.0 is running on `127.0.0.1:3306` (either configure least-privilege credentials with [scripts/init_local_db.sql](scripts/init_local_db.sql) or ensure the schema exists via `scripts/ensure_db.py`), then apply Alembic migrations from `backend/`:

```powershell
.\.venv\Scripts\python.exe scripts\ensure_db.py
cd backend
..\.venv\Scripts\alembic.exe upgrade head
cd ..
.\.venv\Scripts\python.exe scripts\check_db.py
```

### 4. Optional Development-Only Demo Workspace Seeding

To populate sample organization data and the five development-only `.local` test accounts (`owner@projectpulse.local`, `admin@projectpulse.local`, `pm@projectpulse.local`, `member@projectpulse.local`, `viewer@projectpulse.local`) in local MySQL:

```powershell
.\.venv\Scripts\python.exe scripts\seed_demo_workspace.py
```

> **Development-Only Notice:** Demo accounts and login helper buttons are strictly for local development. They require `APP_ENV=development`, `ENABLE_DEV_DEMO_ACCOUNTS=true`, and `VITE_ENABLE_DEMO_ACCOUNTS=true` in local `.env` (all disabled by default in `.env.example`). Production/staging settings validation rejects `ENABLE_DEV_DEMO_ACCOUNTS=true`, and production Vite builds (`vite build`) strip client demo account helpers from the bundle. Note that `seed_demo_workspace.py` seeds the five tenant roles (`ORGANIZATION_OWNER` through `VIEWER`); `PLATFORM_ADMIN` is supported in the RBAC layer and verified in automated tests, not seeded by default.

### 5. Run Backend API Server (Port 8001)

```powershell
.\.venv\Scripts\python.exe -m uvicorn --app-dir backend app.main:app --host 127.0.0.1 --port 8001 --reload
```

Endpoints available:
- `GET http://127.0.0.1:8001/`
- `GET http://127.0.0.1:8001/docs`
- `GET http://127.0.0.1:8001/api/v1/health`
- `GET http://127.0.0.1:8001/api/v1/health/db`

### 6. Frontend Setup, Tests, Build & Dev Server (Port 5173)

```powershell
cd frontend
npm install
npm test
npm run build
npm run dev
```

The Vite dev server runs at `http://127.0.0.1:5173` (and `http://localhost:5173`) and proxies `/api/*` requests to `http://127.0.0.1:8001`.

### 7. Verification & Automated Test Evidence

Run the backend and frontend automated test suites:

```powershell
.\.venv\Scripts\pytest.exe tests -vv
cd frontend
npm test
npm run build
```

Verified automated results:
- **Backend (`pytest tests -vv`):** `70 passed` (`22` integration tests across `test_auth_security.py`, `test_domain_apis.py`, `test_health_api.py`, `test_rbac_and_auth.py`, `test_rbac_matrix.py` using isolated in-memory SQLite + FastAPI `TestClient`; `48` unit tests across foundation, Phase 2 ingestion, Phase 3 cleaning, RBAC, and validator suites).
- **Frontend (`npm test`):** `4` test files, `15 passed` in Vitest + React Testing Library (JSDOM with mocked API service calls).
- **Frontend Build (`npm run build`):** `tsc --noEmit && vite build` passed with exit code `0`.

## Further Documentation

- [docs/ARCHITECTURE_CHECKLIST.md](docs/ARCHITECTURE_CHECKLIST.md) — System architecture and phase breakdown
- [docs/RBAC_PERMISSION_MATRIX.md](docs/RBAC_PERMISSION_MATRIX.md) — 6 roles and 26 granular permissions
- [docs/AUTHENTICATION_AND_SECURITY.md](docs/AUTHENTICATION_AND_SECURITY.md) — JWT rotation, password reset, audit logs & session handling
- [docs/FRONTEND_IMPLEMENTATION.md](docs/FRONTEND_IMPLEMENTATION.md) — React pages, guards, charts & UI architecture
- [docs/DATASET_DOCUMENTATION.md](docs/DATASET_DOCUMENTATION.md) — Public Jira datasets & synthetic data audit
