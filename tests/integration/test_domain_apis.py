"""Integration tests for domain APIs: dashboard, projects, tasks, sprints, resources, baseline risk, alerts, reports."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.main as main_module
from app.database.base import Base
from app.database.session import get_db
from app.services.rbac_service import seed_rbac_defaults


@pytest.fixture()
def domain_client(monkeypatch) -> Iterator[tuple[TestClient, str, dict[str, str], str]]:
    """Provide an authenticated owner client + organization ID with isolated SQLite DB."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    with TestingSessionLocal() as db:
        seed_rbac_defaults(db)

    def _override_get_db() -> Iterator[Session]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(main_module, "SessionLocal", TestingSessionLocal)
    app = main_module.create_app()
    app.dependency_overrides[get_db] = _override_get_db

    with TestClient(app) as client:
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": "lead@acme.dev",
                "password": "LeadPassword!123",
                "full_name": "Sam Lead",
                "organization_name": "Acme Engineering",
            },
        ).json()
        org_id = reg["memberships"][0]["organization_id"]
        headers = {"Authorization": f"Bearer {reg['access_token']}"}
        yield client, org_id, headers, reg["user"]["id"]

    app.dependency_overrides.clear()
    engine.dispose()


def test_full_domain_project_execution_risk_alerts_reports_and_integrations(domain_client) -> None:
    client, org_id, headers, owner_id = domain_client
    now = datetime.now(timezone.utc)

    # 1. Create high-risk project
    proj_res = client.post(
        f"/api/v1/organizations/{org_id}/projects",
        headers=headers,
        json={
            "code": "CLOUD-MIG",
            "name": "Core Cloud Migration",
            "description": "Migrate stateful services to managed Kubernetes.",
            "project_type": "cloud_infra",
            "methodology": "agile_scrum",
            "planned_start_date": (now - timedelta(days=30)).isoformat(),
            "planned_end_date": (now + timedelta(days=15)).isoformat(),
            "planned_budget": 300000,
            "planned_progress": 75.0,
            "actual_progress": 42.0,
            "previous_release_slip_rate": 0.45,
        },
    )
    assert proj_res.status_code == 201, proj_res.text
    proj_id = proj_res.json()["id"]
    assert proj_res.json()["latest_risk_score"] is not None

    # 2. Sprint & Resource creation (overallocated to raise risk)
    sprint_res = client.post(
        f"/api/v1/organizations/{org_id}/projects/{proj_id}/sprints",
        headers=headers,
        json={
            "name": "Sprint 8",
            "sprint_number": 8,
            "start_date": (now - timedelta(days=10)).isoformat(),
            "end_date": (now + timedelta(days=4)).isoformat(),
            "planned_points": 40,
            "completed_points": 16,
            "status": "ACTIVE",
        },
    )
    assert sprint_res.status_code == 201
    sprint_id = sprint_res.json()["id"]

    res_alloc = client.post(
        f"/api/v1/organizations/{org_id}/projects/{proj_id}/resources",
        headers=headers,
        json={
            "user_id": owner_id,
            "member_name": "Sam Lead",
            "role_title": "Principal SRE",
            "weekly_capacity_hours": 40,
            "allocated_hours": 52,
        },
    )
    assert res_alloc.status_code == 201
    assert res_alloc.json()["utilization_pct"] == 130.0

    # 3. Overdue + blocked tasks + dependency
    t1 = client.post(
        f"/api/v1/organizations/{org_id}/projects/{proj_id}/tasks",
        headers=headers,
        json={
            "title": "Cutover database cluster",
            "sprint_id": sprint_id,
            "priority": "CRITICAL",
            "status": "IN_PROGRESS",
            "story_points": 8,
            "is_scope_change": True,
            "due_date": (now - timedelta(days=3)).isoformat(),
        },
    )
    assert t1.status_code == 201
    t1_id = t1.json()["id"]
    assert t1.json()["is_overdue"] is True

    t2 = client.post(
        f"/api/v1/organizations/{org_id}/projects/{proj_id}/tasks",
        headers=headers,
        json={
            "title": "Verify DNS cutover",
            "sprint_id": sprint_id,
            "priority": "HIGH",
            "status": "BLOCKED",
            "story_points": 5,
            "is_scope_change": True,
            "due_date": (now - timedelta(days=1)).isoformat(),
        },
    )
    assert t2.status_code == 201
    t2_id = t2.json()["id"]

    dep = client.post(
        f"/api/v1/organizations/{org_id}/projects/{proj_id}/dependencies",
        headers=headers,
        json={"blocking_task_id": t1_id, "blocked_task_id": t2_id},
    )
    assert dep.status_code == 201

    # Transition task DONE -> TODO increments reopened_count
    client.patch(
        f"/api/v1/organizations/{org_id}/projects/{proj_id}/tasks/{t1_id}",
        headers=headers,
        json={"status": "DONE"},
    )
    reopened = client.patch(
        f"/api/v1/organizations/{org_id}/projects/{proj_id}/tasks/{t1_id}",
        headers=headers,
        json={"status": "IN_PROGRESS"},
    )
    assert reopened.status_code == 200
    assert reopened.json()["reopened_count"] == 1

    # 4. Run baseline prediction
    pred_res = client.post(
        f"/api/v1/organizations/{org_id}/projects/{proj_id}/predict",
        headers=headers,
    )
    assert pred_res.status_code == 200
    pred = pred_res.json()
    assert pred["model_version"] == "baseline-heuristic-0.1.0"
    assert pred["is_ml_model"] is False
    assert pred["risk_score"] >= 50
    assert len(pred["risk_drivers"]) >= 4

    # What-If Simulation lowers risk when capacity & overdue tasks improve
    sim = client.post(
        f"/api/v1/organizations/{org_id}/projects/{proj_id}/simulate",
        headers=headers,
        json={
            "team_capacity_ratio_delta": 0.4,
            "overdue_task_reduction_pct": 0.9,
            "blocked_task_reduction_pct": 0.9,
            "scope_change_reduction": 2,
            "sprint_completion_boost": 0.4,
        },
    )
    assert sim.status_code == 200
    assert sim.json()["risk_delta"] < 0
    assert "Hypothetical" in sim.json()["hypothetical_disclaimer"]

    # 5. Alerts & Recommendations lifecycle
    alerts_res = client.get(f"/api/v1/organizations/{org_id}/alerts", headers=headers)
    assert alerts_res.status_code == 200
    alerts = alerts_res.json()
    assert len(alerts) >= 1
    alert_id = alerts[0]["id"]

    ack = client.patch(
        f"/api/v1/organizations/{org_id}/alerts/{alert_id}",
        headers=headers,
        json={"status": "ACKNOWLEDGED"},
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "ACKNOWLEDGED"

    recs_res = client.get(
        f"/api/v1/organizations/{org_id}/projects/{proj_id}/recommendations",
        headers=headers,
    )
    assert recs_res.status_code == 200
    assert len(recs_res.json()) >= 1
    rec_id = recs_res.json()[0]["id"]
    assert (
        client.patch(
            f"/api/v1/organizations/{org_id}/recommendations/{rec_id}",
            headers=headers,
            json={"status": "IN_PROGRESS"},
        ).status_code
        == 200
    )

    # 6. Dashboard Summary
    dash = client.get(f"/api/v1/organizations/{org_id}/dashboard/summary", headers=headers)
    assert dash.status_code == 200
    dash_data = dash.json()
    assert dash_data["total_projects"] == 1
    assert dash_data["overdue_tasks"] == 2
    assert dash_data["active_alerts"] >= 1
    assert len(dash_data["risk_distribution"]) == 4

    # 7. Reports CSV & JSON export
    csv_report = client.get(
        f"/api/v1/organizations/{org_id}/reports/projects/{proj_id}?format=csv",
        headers=headers,
    )
    assert csv_report.status_code == 200
    assert "text/csv" in csv_report.headers["content-type"]
    assert "CLOUD-MIG" in csv_report.text

    # 8. Jira Integration & Notification Preferences
    jira_conn = client.post(
        f"/api/v1/organizations/{org_id}/integrations/jira/connect",
        headers=headers,
        json={
            "name": "Acme Jira",
            "base_url": "https://acme.atlassian.net",
            "project_key": "CLOUD",
            "auth_mode": "oauth2",
        },
    )
    assert jira_conn.status_code == 201
    jira_sync = client.post(
        f"/api/v1/organizations/{org_id}/integrations/jira/sync",
        headers=headers,
    )
    assert jira_sync.status_code == 200
    assert "DRY_RUN_VALIDATED" in jira_sync.json()["last_sync_status"]

    pref = client.patch(
        f"/api/v1/organizations/{org_id}/notifications/settings",
        headers=headers,
        json={"min_severity": "HIGH", "digest_frequency": "DAILY"},
    )
    assert pref.status_code == 200
    assert pref.json()["min_severity"] == "HIGH"
