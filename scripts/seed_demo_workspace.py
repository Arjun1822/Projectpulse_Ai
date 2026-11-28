r"""Developer utility script to idempotently populate MySQL with an RBAC-enabled local test workspace.

Usage:
    .\.venv\Scripts\python.exe scripts\seed_demo_workspace.py
"""

from __future__ import annotations

import argparse
from datetime import timedelta
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402

from app.core.rbac import RoleName  # noqa: E402
from app.core.security import hash_password, utc_now  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402
from app.models.project import (  # noqa: E402
    Project,
    Resource,
    Sprint,
    Task,
    TaskDependency,
)
from app.models.rbac import (  # noqa: E402
    Organization,
    OrganizationMember,
    ProjectMembership,
    User,
)
from app.models.risk import Integration, NotificationPreference  # noqa: E402
from app.services.rbac_service import record_audit_log, seed_rbac_defaults  # noqa: E402
from app.services.risk_baseline_service import run_project_risk_assessment  # noqa: E402


def seed_local_workspace(default_password: str = "PulseDev!2026") -> dict[str, str]:
    """Create or ensure a realistic local multi-role organization in MySQL."""
    db = SessionLocal()
    try:
        roles = seed_rbac_defaults(db)

        def _get_or_create_user(email: str, full_name: str, is_platform_admin: bool = False) -> User:
            user = db.scalar(select(User).where(User.email == email))
            if user is None:
                user = User(
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(default_password),
                    is_active=True,
                    is_platform_admin=is_platform_admin,
                )
                db.add(user)
                db.flush()
            return user

        owner = _get_or_create_user("owner@projectpulse.local", "Elena Vance (Owner)")
        admin = _get_or_create_user("admin@projectpulse.local", "Marcus Chen (Org Admin)")
        pm = _get_or_create_user("pm@projectpulse.local", "Priya Nair (PM)")
        dev = _get_or_create_user("member@projectpulse.local", "Jordan Lee (Engineer)")
        viewer = _get_or_create_user("viewer@projectpulse.local", "Samir Patel (Viewer)")

        org = db.scalar(select(Organization).where(Organization.slug == "acme-engineering"))
        if org is None:
            org = Organization(
                name="Acme Cloud Engineering",
                slug="acme-engineering",
                industry="Cloud SaaS",
                settings_json={"delay_tolerance_days": 3},
            )
            db.add(org)
            db.flush()

        role_assignments = [
            (owner, RoleName.ORGANIZATION_OWNER.value),
            (admin, RoleName.ORGANIZATION_ADMIN.value),
            (pm, RoleName.PROJECT_MANAGER.value),
            (dev, RoleName.TEAM_MEMBER.value),
            (viewer, RoleName.VIEWER.value),
        ]
        for user, rname in role_assignments:
            mem = db.scalar(
                select(OrganizationMember).where(
                    OrganizationMember.organization_id == org.id,
                    OrganizationMember.user_id == user.id,
                )
            )
            if mem is None:
                db.add(
                    OrganizationMember(
                        organization_id=org.id,
                        user_id=user.id,
                        role_id=roles[rname].id,
                        status="active",
                    )
                )
            pref = db.scalar(
                select(NotificationPreference).where(
                    NotificationPreference.organization_id == org.id,
                    NotificationPreference.user_id == user.id,
                )
            )
            if pref is None:
                db.add(NotificationPreference(organization_id=org.id, user_id=user.id))

        now = utc_now()
        sample_projects = [
            {
                "code": "CORE-PAY",
                "name": "Payment Gateway v3 Migration",
                "description": "PCI-DSS token vault cutover and real-time settlement telemetry.",
                "project_type": "platform_api",
                "methodology": "agile_scrum",
                "status": "IN_PROGRESS",
                "planned_start_date": now - timedelta(days=45),
                "planned_end_date": now + timedelta(days=20),
                "planned_progress": 72.0,
                "actual_progress": 49.0,
                "planned_budget": 240000.0,
                "actual_cost_to_date": 168000.0,
                "previous_release_slip_rate": 0.42,
                "tasks": [
                    ("Ledger idempotency key migration", "CRITICAL", "IN_PROGRESS", 8, True, -4),
                    ("Bank webhook retry circuit breaker", "HIGH", "BLOCKED", 5, False, -2),
                    ("Regression test suite for settlement API", "HIGH", "TODO", 5, True, 5),
                    ("Security penetration signoff", "CRITICAL", "DONE", 8, False, -10),
                ],
                "capacity": (40.0, 50.0),
                "sprint_pts": (40, 22),
            },
            {
                "code": "OBS-UI",
                "name": "Telemetry Console Refresh",
                "description": "Frontend observability console with multi-tenant RBAC guards.",
                "project_type": "web_app",
                "methodology": "kanban",
                "status": "IN_PROGRESS",
                "planned_start_date": now - timedelta(days=25),
                "planned_end_date": now + timedelta(days=35),
                "planned_progress": 45.0,
                "actual_progress": 52.0,
                "planned_budget": 140000.0,
                "actual_cost_to_date": 62000.0,
                "previous_release_slip_rate": 0.12,
                "tasks": [
                    ("Implement accessible keyboard grid navigation", "MEDIUM", "DONE", 5, False, -5),
                    ("Add filter persistence across dashboards", "LOW", "DONE", 3, False, -1),
                    ("Publish release notes & changelog", "LOW", "IN_PROGRESS", 2, False, 10),
                ],
                "capacity": (40.0, 32.0),
                "sprint_pts": (30, 29),
            },
            {
                "code": "ML-PIPE",
                "name": "Feature Store Ingestion Pipeline",
                "description": "Hourly point-in-time feature aggregation with data leakage checks.",
                "project_type": "data_pipeline",
                "methodology": "agile_scrum",
                "status": "AT_RISK",
                "planned_start_date": now - timedelta(days=60),
                "planned_end_date": now + timedelta(days=12),
                "planned_progress": 80.0,
                "actual_progress": 58.0,
                "planned_budget": 195000.0,
                "actual_cost_to_date": 141000.0,
                "previous_release_slip_rate": 0.35,
                "tasks": [
                    ("Backfill Jira historical sprint snapshots", "HIGH", "IN_REVIEW", 8, False, -1),
                    ("Resolve schema drift in issue changelog", "CRITICAL", "BLOCKED", 8, True, -3),
                    ("Add automated null-ratio quality gate", "MEDIUM", "TODO", 3, False, 4),
                ],
                "capacity": (40.0, 44.0),
                "sprint_pts": (35, 24),
            },
        ]

        created_projects = []
        for spec in sample_projects:
            proj = db.scalar(
                select(Project).where(
                    Project.organization_id == org.id,
                    Project.code == spec["code"],
                )
            )
            if proj is None:
                proj = Project(
                    organization_id=org.id,
                    owner_user_id=pm.id,
                    code=spec["code"],
                    name=spec["name"],
                    description=spec["description"],
                    project_type=spec["project_type"],
                    methodology=spec["methodology"],
                    status=spec["status"],
                    planned_start_date=spec["planned_start_date"],
                    planned_end_date=spec["planned_end_date"],
                    planned_progress=spec["planned_progress"],
                    actual_progress=spec["actual_progress"],
                    planned_budget=spec["planned_budget"],
                    actual_cost_to_date=spec["actual_cost_to_date"],
                    previous_release_slip_rate=spec["previous_release_slip_rate"],
                    data_origin="production",
                )
                db.add(proj)
                db.flush()

                for u, rname in [(pm, "PROJECT_MANAGER"), (dev, "TEAM_MEMBER"), (viewer, "VIEWER")]:
                    db.add(
                        ProjectMembership(
                            organization_id=org.id,
                            project_id=proj.id,
                            user_id=u.id,
                            project_role=rname,
                        )
                    )

                sp_planned, sp_done = spec["sprint_pts"]
                sprint = Sprint(
                    organization_id=org.id,
                    project_id=proj.id,
                    name="Sprint 14",
                    sprint_number=14,
                    start_date=now - timedelta(days=10),
                    end_date=now + timedelta(days=4),
                    planned_points=sp_planned,
                    completed_points=sp_done,
                    status="ACTIVE",
                )
                db.add(sprint)
                db.flush()

                cap, alloc = spec["capacity"]
                db.add(
                    Resource(
                        organization_id=org.id,
                        project_id=proj.id,
                        user_id=dev.id,
                        member_name=dev.full_name,
                        role_title="Senior Backend Engineer",
                        weekly_capacity_hours=cap,
                        allocated_hours=alloc,
                    )
                )

                task_objs = []
                for title, prio, st, pts, scope_chg, due_offset in spec["tasks"]:
                    t = Task(
                        organization_id=org.id,
                        project_id=proj.id,
                        sprint_id=sprint.id,
                        assignee_user_id=dev.id,
                        title=title,
                        priority=prio,
                        status=st,
                        story_points=pts,
                        is_scope_change=scope_chg,
                        due_date=now + timedelta(days=due_offset),
                        completed_at=now if st == "DONE" else None,
                    )
                    db.add(t)
                    task_objs.append(t)
                db.flush()

                if len(task_objs) >= 2 and task_objs[1].status == "BLOCKED":
                    db.add(
                        TaskDependency(
                            organization_id=org.id,
                            project_id=proj.id,
                            blocking_task_id=task_objs[0].id,
                            blocked_task_id=task_objs[1].id,
                        )
                    )
                created_projects.append(proj)

        if db.scalar(select(Integration).where(Integration.organization_id == org.id)) is None:
            db.add(
                Integration(
                    organization_id=org.id,
                    provider="jira",
                    name="Acme Jira Cloud",
                    base_url="https://acme-eng.atlassian.net",
                    project_key="COREPAY",
                    auth_mode="oauth2",
                    status="CONFIGURED",
                    created_by_user_id=owner.id,
                )
            )

        record_audit_log(
            db,
            organization_id=org.id,
            actor_user_id=owner.id,
            action="workspace.seeded",
            resource_type="organization",
            resource_id=org.id,
            details={"projects_seeded": len(created_projects)},
        )
        db.commit()

        for proj in created_projects:
            run_project_risk_assessment(db, proj)

        return {
            "organization_id": org.id,
            "organization_name": org.name,
            "owner_email": owner.email,
            "admin_email": admin.email,
            "pm_email": pm.email,
            "member_email": dev.email,
            "viewer_email": viewer.email,
            "password": default_password,
        }
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed local MySQL workspace for UI exploration.")
    parser.add_argument("--password", default="PulseDev!2026")
    args = parser.parse_args()
    summary = seed_local_workspace(default_password=args.password)
    print(summary)
