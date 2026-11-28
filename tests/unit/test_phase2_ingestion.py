"""Unit tests for Phase 2 dataset ingestion, inspection, and synthetic generation."""

from pathlib import Path
import zipfile

from datetime import datetime, timedelta

import pandas as pd
import pytest

from machine_learning.ingestion.inspect_public_datasets import _inspect_dataframe
from machine_learning.ingestion.public_datasets import _safe_extract_zip
from machine_learning.ingestion.quality_audit import audit_synthetic_tables
from machine_learning.ingestion.synthetic_generator import (
    PROJECT_TYPES,
    SCENARIOS,
    SyntheticGenerationConfig,
    _compute_project_snapshot_row,
    generate_synthetic_datasets,
)


def test_synthetic_generator_relational_temporal_and_origin_integrity() -> None:
    """Synthetic datasets must maintain relational, temporal, and origin invariants."""
    cfg = SyntheticGenerationConfig(
        seed=123,
        num_projects=120,
        min_snapshots_per_project=6,
        max_snapshots_per_project=8,
        min_tasks_per_project=16,
        max_tasks_per_project=20,
        min_resources_per_project=3,
        max_resources_per_project=4,
    )
    result = generate_synthetic_datasets(config=cfg, output_dir=None)
    tables = result["tables"]
    audit = audit_synthetic_tables(tables)

    assert audit["overall_passed"] is True
    assert set(tables["projects"]["project_type"]).issubset(set(PROJECT_TYPES))
    assert set(tables["projects"]["scenario_tag"]).issubset(set(SCENARIOS))
    assert len(tables["projects"]["scenario_tag"].unique()) >= 8
    assert len(tables["projects"]["project_type"].unique()) == len(PROJECT_TYPES)


def test_synthetic_generator_is_reproducible_for_same_seed() -> None:
    """Identical seeds must produce identical synthetic project and snapshot tables."""
    cfg = SyntheticGenerationConfig(
        seed=777,
        num_projects=25,
        min_snapshots_per_project=5,
        max_snapshots_per_project=6,
        min_tasks_per_project=10,
        max_tasks_per_project=12,
    )
    run_a = generate_synthetic_datasets(config=cfg, output_dir=None)
    run_b = generate_synthetic_datasets(config=cfg, output_dir=None)

    pd.testing.assert_frame_equal(run_a["tables"]["projects"], run_b["tables"]["projects"])
    pd.testing.assert_frame_equal(run_a["tables"]["project_snapshots"], run_b["tables"]["project_snapshots"])


def test_incomplete_projects_never_receive_synthetic_delay_label() -> None:
    """Incomplete projects must retain missing release_delayed instead of 0/1."""
    cfg = SyntheticGenerationConfig(
        seed=99,
        num_projects=40,
        incomplete_project_ratio=0.25,
        min_snapshots_per_project=4,
        max_snapshots_per_project=5,
        min_tasks_per_project=10,
        max_tasks_per_project=12,
    )
    tables = generate_synthetic_datasets(config=cfg, output_dir=None)["tables"]
    incomplete_releases = tables["releases"].loc[~tables["releases"]["is_completed"]]
    incomplete_snaps = tables["project_snapshots"].loc[~tables["project_snapshots"]["is_completed_project"]]

    assert len(incomplete_releases) > 0
    assert incomplete_releases["release_delayed"].isna().all()
    assert incomplete_snaps["release_delayed"].isna().all()


def test_snapshot_values_stay_within_valid_bounds() -> None:
    """Snapshot progress, ratio, and count features must satisfy physical bounds."""
    cfg = SyntheticGenerationConfig(seed=11, num_projects=30)
    snaps = generate_synthetic_datasets(config=cfg, output_dir=None)["tables"]["project_snapshots"]

    assert (snaps["planned_progress"] >= 0.0).all()
    assert (snaps["planned_progress"] <= 100.0).all()
    assert (snaps["actual_progress"] >= 0.0).all()
    assert (snaps["actual_progress"] <= 100.0).all()
    assert (snaps["overdue_task_ratio"] >= 0.0).all()
    assert (snaps["overdue_task_ratio"] <= 1.0).all()
    assert (snaps["blocked_task_ratio"] >= 0.0).all()
    assert (snaps["blocked_task_ratio"] <= 1.0).all()


def test_inspect_dataframe_measures_missing_duplicates_and_hris_hits() -> None:
    """Public dataset inspector must measure exact missingness, duplicates, and HRIS tokens."""
    df = pd.DataFrame(
        {
            "collection": ["Apache", "HRIS", "Apache", None],
            "slipped": [1, 0, 1, 1],
            "estimate": [5.0, None, 5.0, 2.0],
        }
    )
    # Row 0 and Row 2 are exact duplicates
    stats = _inspect_dataframe(df, "sample.parquet")
    assert stats["rows"] == 4
    assert stats["columns"] == 3
    assert stats["duplicate_rows"] == 1
    assert stats["missing_percentages"]["collection"] == 25.0
    assert stats["missing_percentages"]["estimate"] == 25.0
    assert stats["hris_token_matches"]["collection"] == 1


def test_safe_extract_zip_blocks_path_traversal(tmp_path: Path) -> None:
    """Zip extraction must reject path traversal attempts."""
    evil_zip = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../../outside.txt", "malicious")

    extract_dir = tmp_path / "extract"
    extract_dir.mkdir()
    with pytest.raises(ValueError, match="Unsafe zip path"):
        _safe_extract_zip(evil_zip, extract_dir)


def test_point_in_time_snapshot_prevents_future_data_leakage() -> None:
    """Changing tasks/events strictly after snap_ts must not alter snapshot features at snap_ts."""
    t0 = datetime(2025, 1, 1)
    snap_ts = datetime(2025, 1, 20)
    baseline_deadline = datetime(2025, 3, 1)

    base_tasks = [
        {
            "task_id": "T1",
            "assignee_resource_id": "R1",
            "task_type": "story",
            "priority": "HIGH",
            "story_points": 5,
            "is_scope_change": False,
            "_created_dt": t0 + timedelta(days=1),
            "_due_dt": t0 + timedelta(days=15),
        },
        {
            "task_id": "T2",
            "assignee_resource_id": "R1",
            "task_type": "bug",
            "priority": "CRITICAL",
            "story_points": 8,
            "is_scope_change": True,
            "_created_dt": t0 + timedelta(days=25),  # Future task after snap_ts
            "_due_dt": t0 + timedelta(days=40),
        },
    ]
    events_a = {
        "T1": [(t0 + timedelta(days=1), "TODO"), (t0 + timedelta(days=3), "IN_PROGRESS"), (t0 + timedelta(days=30), "DONE")],
        "T2": [(t0 + timedelta(days=25), "TODO"), (t0 + timedelta(days=28), "DONE")],
    }
    # Perturb all events strictly after snap_ts
    events_b = {
        "T1": [(t0 + timedelta(days=1), "TODO"), (t0 + timedelta(days=3), "IN_PROGRESS"), (t0 + timedelta(days=21), "REOPENED")],
        "T2": [(t0 + timedelta(days=25), "TODO")],
    }
    deps_a = [{"blocked_task_id": "T1", "_created_dt": t0 + timedelta(days=2), "_resolved_dt": t0 + timedelta(days=30)}]
    deps_b = [{"blocked_task_id": "T1", "_created_dt": t0 + timedelta(days=2), "_resolved_dt": None}]

    sprints = [{"_end_dt": t0 + timedelta(days=14), "planned_points": 10, "completed_points": 8}]
    reassignments_a = [t0 + timedelta(days=5), t0 + timedelta(days=25)]
    reassignments_b = [t0 + timedelta(days=5)]

    snap_a = _compute_project_snapshot_row(
        snapshot_id="S1",
        org_id="O1",
        project_id="P1",
        release_id="REL1",
        snap_ts=snap_ts,
        planned_start=t0,
        baseline_deadline=baseline_deadline,
        baseline_duration_days=59,
        prev_slip_rate=0.2,
        base_weekly_capacity=40.0,
        n_resources=2,
        project_resource_ids=["R1", "R2"],
        project_tasks=base_tasks,
        task_events_map=events_a,
        project_deps=deps_a,
        project_sprints=sprints,
        reassignment_timestamps=reassignments_a,
        is_completed=True,
        release_delayed=0,
    )
    snap_b = _compute_project_snapshot_row(
        snapshot_id="S1",
        org_id="O1",
        project_id="P1",
        release_id="REL1",
        snap_ts=snap_ts,
        planned_start=t0,
        baseline_deadline=baseline_deadline,
        baseline_duration_days=59,
        prev_slip_rate=0.2,
        base_weekly_capacity=40.0,
        n_resources=2,
        project_resource_ids=["R1", "R2"],
        project_tasks=base_tasks,
        task_events_map=events_b,
        project_deps=deps_b,
        project_sprints=sprints,
        reassignment_timestamps=reassignments_b,
        is_completed=True,
        release_delayed=1,
    )

    assert snap_a is not None and snap_b is not None
    for key in snap_a:
        if key != "release_delayed":
            assert snap_a[key] == snap_b[key], f"Future perturbation leaked into {key}"


def test_quality_audit_flags_dependency_and_duplicate_violations() -> None:
    """audit_synthetic_tables must fail when causal or key invariants are broken."""
    cfg = SyntheticGenerationConfig(seed=42, num_projects=20)
    tables = generate_synthetic_datasets(config=cfg, output_dir=None)["tables"]

    # Inject a duplicate primary key and broken dependency timestamp
    bad_projects = pd.concat([tables["projects"], tables["projects"].iloc[[0]]], ignore_index=True)
    bad_tables = {**tables, "projects": bad_projects}
    res = audit_synthetic_tables(bad_tables)
    assert res["overall_passed"] is False
    assert res["duplicate_primary_keys"]["projects"] == 1

    if len(tables["task_dependencies"]) > 0:
        bad_deps = tables["task_dependencies"].copy()
        bad_deps.loc[bad_deps.index[0], "resolved_at"] = "2000-01-01T00:00:00+00:00"
        res_dep = audit_synthetic_tables({**tables, "task_dependencies": bad_deps})
        assert res_dep["overall_passed"] is False
        assert res_dep["temporal_consistency"]["deps_resolved_after_created"] is False


def test_ensure_db_identifier_validation() -> None:
    """SQL identifier validator must allow safe names and block injection characters."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "ensure_db", Path(__file__).resolve().parents[2] / "scripts" / "ensure_db.py"
    )
    assert spec is not None and spec.loader is not None
    # Verify scripts/ensure_db.py loads cleanly with _bootstrap helper
    import sys

    scripts_dir = str(Path(__file__).resolve().parents[2] / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.validate_db_identifier("projectpulse_ai") == "projectpulse_ai"
    with pytest.raises(ValueError, match="Invalid MySQL database identifier"):
        mod.validate_db_identifier("bad; DROP TABLE users;")
