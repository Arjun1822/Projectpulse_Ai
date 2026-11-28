"""Download and catalog verified public Jira datasets for ProjectPulse AI."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
import zipfile

import requests

logger = logging.getLogger(__name__)

from machine_learning.config import PROJECT_ROOT, RAW_DATA_DIR


@dataclass(frozen=True)
class PublicDatasetSpec:
    """Metadata specification for a verified public dataset."""

    key: str
    title: str
    source_url: str
    upstream_origin: str
    license_name: str
    version_ref: str
    files: dict[str, str]
    notes: str


PUBLIC_DATASET_SPECS: tuple[PublicDatasetSpec, ...] = (
    PublicDatasetSpec(
        key="jira_release_slip",
        title="MA-PMO Jira Release Slip Dataset",
        source_url="https://huggingface.co/datasets/ma-pmo/jira-release-slip",
        upstream_origin="The Public Jira Dataset (Montgomery, Luders, Maalej; Zenodo v7, DOI: 10.5281/zenodo.15719919)",
        license_name="CC BY 4.0",
        version_ref="b962a6c136cff2a546ce45a06ffd2d2a72624961",
        files={
            "README.md": "https://huggingface.co/datasets/ma-pmo/jira-release-slip/raw/main/README.md",
            "DATA_PROVENANCE.md": "https://huggingface.co/datasets/ma-pmo/jira-release-slip/raw/main/DATA_PROVENANCE.md",
            "PRIVACY.md": "https://huggingface.co/datasets/ma-pmo/jira-release-slip/raw/main/PRIVACY.md",
            "stats.json": "https://huggingface.co/datasets/ma-pmo/jira-release-slip/raw/main/stats.json",
            "k14/train.parquet": "https://huggingface.co/datasets/ma-pmo/jira-release-slip/resolve/main/k14/train.parquet",
            "k14/test.parquet": "https://huggingface.co/datasets/ma-pmo/jira-release-slip/resolve/main/k14/test.parquet",
            "k28/train.parquet": "https://huggingface.co/datasets/ma-pmo/jira-release-slip/resolve/main/k28/train.parquet",
            "k28/test.parquet": "https://huggingface.co/datasets/ma-pmo/jira-release-slip/resolve/main/k28/test.parquet",
        },
        notes="Issue-level release slip classification (whether an open issue at T-14 or T-28 made its target release).",
    ),
    PublicDatasetSpec(
        key="jira_release_readiness",
        title="MA-PMO Jira Release Readiness Dataset",
        source_url="https://huggingface.co/datasets/ma-pmo/jira-release-readiness",
        upstream_origin="The Public Jira Dataset (Montgomery, Luders, Maalej; Zenodo v7, DOI: 10.5281/zenodo.15719919)",
        license_name="CC BY 4.0",
        version_ref="bf85af7a1e1a15966c81b217931f38326214cac0",
        files={
            "README.md": "https://huggingface.co/datasets/ma-pmo/jira-release-readiness/raw/main/README.md",
            "DATA_PROVENANCE.md": "https://huggingface.co/datasets/ma-pmo/jira-release-readiness/raw/main/DATA_PROVENANCE.md",
            "stats.json": "https://huggingface.co/datasets/ma-pmo/jira-release-readiness/raw/main/stats.json",
            "k14/train.parquet": "https://huggingface.co/datasets/ma-pmo/jira-release-readiness/resolve/main/k14/train.parquet",
            "k14/test.parquet": "https://huggingface.co/datasets/ma-pmo/jira-release-readiness/resolve/main/k14/test.parquet",
            "k28/train.parquet": "https://huggingface.co/datasets/ma-pmo/jira-release-readiness/resolve/main/k28/train.parquet",
            "k28/test.parquet": "https://huggingface.co/datasets/ma-pmo/jira-release-readiness/resolve/main/k28/test.parquet",
        },
        notes="Release-level aggregate snapshots at T-14 and T-28 measuring share of open issues that slipped.",
    ),
    PublicDatasetSpec(
        key="jira_sprint_delivery",
        title="MA-PMO Jira Sprint Delivery Dataset",
        source_url="https://huggingface.co/datasets/ma-pmo/jira-sprint-delivery",
        upstream_origin="The Public Jira Dataset (Montgomery, Luders, Maalej; Zenodo v7, DOI: 10.5281/zenodo.15719919)",
        license_name="CC BY 4.0",
        version_ref="8505ea4990d47a7f529f7f0341aebd7c619ad212",
        files={
            "README.md": "https://huggingface.co/datasets/ma-pmo/jira-sprint-delivery/raw/main/README.md",
            "stats.json": "https://huggingface.co/datasets/ma-pmo/jira-sprint-delivery/raw/main/stats.json",
            "sprints/train.parquet": "https://huggingface.co/datasets/ma-pmo/jira-sprint-delivery/resolve/main/sprints/train.parquet",
            "sprints/test.parquet": "https://huggingface.co/datasets/ma-pmo/jira-sprint-delivery/resolve/main/sprints/test.parquet",
        },
        notes="Sprint-level delivery metrics across 5,117 real Jira sprints (completion rate, scope changes, completion timing).",
    ),
    PublicDatasetSpec(
        key="kaggle_agile_jira_sample",
        title="Sample Jira Data for Agile Analysis (Kaggle)",
        source_url="https://www.kaggle.com/datasets/chadwambles/sample-jira-data-for-agile-analysis",
        upstream_origin="Kaggle Community Dataset (chadwambles)",
        license_name="CC0: Public Domain",
        version_ref="kaggle-v1",
        files={
            "archive.zip": "https://www.kaggle.com/api/v1/datasets/download/chadwambles/sample-jira-data-for-agile-analysis",
        },
        notes="Small Jira agile analysis export containing stories, bugs, teams, and sprint metadata.",
    ),
    PublicDatasetSpec(
        key="kaggle_jira_public",
        title="Jira Dataset Public (Kaggle - cesaranasco)",
        source_url="https://www.kaggle.com/datasets/cesaranasco/jira-dataset",
        upstream_origin="Kaggle Community Dataset (cesaranasco)",
        license_name="Apache 2.0",
        version_ref="kaggle-v1",
        files={
            "archive.zip": "https://www.kaggle.com/api/v1/datasets/download/cesaranasco/jira-dataset",
        },
        notes="Public Jira issue dump exported to tabular format; inspected for schema and project key coverage (including HRIS check).",
    ),
)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_extract_zip(zip_path: Path, target_dir: Path) -> list[str]:
    extracted: list[str] = []
    target_root = target_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            member_path = (target_root / member.filename).resolve()
            if not str(member_path).startswith(str(target_root)):
                raise ValueError(f"Unsafe zip path detected: {member.filename}")
            zf.extract(member, target_root)
            if not member.is_dir():
                extracted.append(member.filename)
    return extracted


def _display_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(PROJECT_ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


def download_file(url: str, destination: Path, timeout_seconds: int = 60) -> dict[str, object]:
    """Download a remote file via streaming HTTP GET and return metadata."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": "ProjectPulseAI-Ingestion/1.0"}
    with requests.get(url, headers=headers, stream=True, timeout=timeout_seconds, allow_redirects=True) as resp:
        resp.raise_for_status()
        with destination.open("wb") as out:
            for chunk in resp.iter_content(chunk_size=65536):
                if chunk:
                    out.write(chunk)
    size_bytes = destination.stat().st_size
    if size_bytes == 0:
        raise ValueError(f"Downloaded empty file from {url}")
    return {
        "path": _display_path(destination),
        "bytes": size_bytes,
        "sha256": _sha256_file(destination),
    }


def download_public_datasets(
    output_dir: Path = RAW_DATA_DIR,
    keys: set[str] | None = None,
    skip_existing: bool = True,
    include_large_optional: bool = False,
) -> dict[str, object]:
    """Download configured public datasets and write manifest.json."""
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "manifest.json"
    existing_datasets: dict[str, object] = {}
    if keys is not None and manifest_path.exists():
        existing_datasets = json.loads(manifest_path.read_text(encoding="utf-8")).get("datasets", {})
    manifest: dict[str, object] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hris_jira_public_search_status": (
            "No standalone public dataset titled 'HRIS Jira Project Dataset' was found on "
            "Hugging Face, Kaggle, Zenodo, or GitHub during Phase 2 inspection (corporate HRIS+Jira "
            "records typically remain private due to employee PII). Public Jira release/sprint "
            "datasets and Kaggle agile Jira exports are downloaded below and inspected for HRIS presence."
        ),
        "datasets": dict(existing_datasets),
    }

    for spec in PUBLIC_DATASET_SPECS:
        if keys is not None and spec.key not in keys:
            continue
        if spec.key == "kaggle_jira_public" and not include_large_optional and keys is None:
            manifest["datasets"][spec.key] = {
                **asdict(spec),
                "files": {},
                "extracted_files": [],
                "download_status": "skipped_throttled",
                "downloaded_at_utc": None,
                "error": (
                    "25.4 MB archive throttled to ~2.5 KB/s from Kaggle CDN during Phase 2 download; "
                    "pass include_large_optional=True to retry."
                ),
            }
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            continue

        dataset_dir = output_dir / spec.key
        dataset_dir.mkdir(parents=True, exist_ok=True)
        entry: dict[str, object] = {
            **asdict(spec),
            "files": {},
            "extracted_files": [],
            "download_status": "pending",
            "downloaded_at_utc": None,
            "error": None,
        }
        try:
            downloaded_files: dict[str, object] = {}
            extracted_files: list[str] = []
            for rel_path, url in spec.files.items():
                dest = dataset_dir / rel_path
                if skip_existing and dest.exists() and dest.stat().st_size > 0:
                    file_meta = {
                        "path": _display_path(dest),
                        "bytes": dest.stat().st_size,
                        "sha256": _sha256_file(dest),
                    }
                else:
                    file_meta = download_file(url, dest)
                downloaded_files[rel_path] = file_meta
                if dest.suffix.lower() == ".zip":
                    extracted_files.extend(_safe_extract_zip(dest, dataset_dir))
            entry["files"] = downloaded_files
            entry["extracted_files"] = extracted_files
            entry["download_status"] = "downloaded"
            entry["downloaded_at_utc"] = datetime.now(timezone.utc).isoformat()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed downloading %s: %s", spec.key, exc)
            entry["download_status"] = "failed"
            entry["error"] = f"{type(exc).__name__}: {exc}"

        manifest["datasets"][spec.key] = entry
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return manifest


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    result = download_public_datasets()
    for ds_key, ds_info in result["datasets"].items():
        print(f"{ds_key}: {ds_info['download_status']} (error={ds_info['error']})")
