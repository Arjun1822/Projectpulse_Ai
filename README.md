# ProjectPulse AI

**Project Delay Risk Predictor & Early Warning System**

ProjectPulse AI is a production-oriented, multi-tenant software project monitoring platform that predicts whether software projects or releases are likely to miss their approved baseline delivery deadlines, explains the drivers using SHAP, raises deduplicated early-warning alerts, recommends corrective actions, simulates what-if interventions, and generates downloadable risk reports.

> **Current Status:** **Phase 1 — Repository & Architecture Foundation** (Code, builds, and unit/integration tests validated; live MySQL user/schema provisioning pending local credentials or Docker daemon startup).

## Repository Structure

```text
projectTracker/
├── frontend/                   # React 18 + TypeScript + Vite + Tailwind CSS SaaS UI
├── backend/                    # FastAPI + SQLAlchemy 2.x + Alembic + ML/Alert services
├── machine_learning/           # Data ingestion, preprocessing, feature engineering, training, SHAP
├── tests/                      # Pytest unit, integration, and E2E tests
├── docs/                       # Architecture checklist, SRS, EDA, ML, security & ops docs
├── scripts/                    # Database initialization & connectivity utilities
└── docker/                     # Container & Nginx reverse-proxy configuration
```

## Prerequisites

- **Python:** `3.12.4` (and `uv` or `pip`)
- **Node.js & npm:** `v22.15.0` / `10.9.2`
- **Database:** MySQL `8.0` (InnoDB, `utf8mb4`)
- **Optional Containers:** Docker Desktop (`docker` + `docker-compose`)

## Local Development Setup & Startup

### 1. Environment Variables
Copy `.env.example` to `.env` (already created locally) and set `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, and `MYSQL_DATABASE`:
```powershell
Copy-Item .env.example .env
```
> Leave `DATABASE_URL` commented out unless you want a single connection string to override the individual `MYSQL_*` variables.

### 2. Backend Virtual Environment (Python 3.12)
```powershell
uv venv --python "C:\Users\aduva\AppData\Local\Programs\Python\Python312\python.exe" .venv
uv pip install --python .\.venv\Scripts\python.exe -r backend\requirements-dev.txt
```

### 3. Local MySQL 8.0 Provisioning & Connection Check
Update the placeholder password in [scripts/init_local_db.sql](scripts/init_local_db.sql) to match `MYSQL_PASSWORD` in `.env`, then run it as your MySQL administrator (for example `root`):
```powershell
& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -h 127.0.0.1 -P 3306 -u root -p < scripts\init_local_db.sql
.\.venv\Scripts\python.exe scripts\check_db.py
```

### 4. Validate Alembic Configuration
Run Alembic from the `backend/` directory:
```powershell
cd backend
..\.venv\Scripts\alembic.exe heads
..\.venv\Scripts\alembic.exe upgrade base --sql
cd ..
```

### 5. Run Backend API Server
```powershell
.\.venv\Scripts\python.exe -m uvicorn --app-dir backend app.main:app --host 127.0.0.1 --port 8000 --reload
```
Endpoints available:
- `GET http://127.0.0.1:8000/`
- `GET http://127.0.0.1:8000/docs`
- `GET http://127.0.0.1:8000/api/v1/health`
- `GET http://127.0.0.1:8000/api/v1/health/db`

### 6. Frontend Setup, Tests & Build
```powershell
cd frontend
npm install
npm test
npm run build
npm run dev
```
The Vite dev server runs at `http://localhost:5173` and proxies `/api/*` requests to `http://127.0.0.1:8000`.

### 7. Run Backend Tests
```powershell
.\.venv\Scripts\python.exe -m pytest tests -v
```

See [docs/ARCHITECTURE_CHECKLIST.md](docs/ARCHITECTURE_CHECKLIST.md) for the architecture diagrams and the 14-phase implementation roadmap.
