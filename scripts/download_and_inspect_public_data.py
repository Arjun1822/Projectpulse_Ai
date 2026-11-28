"""Download and inspect public Jira datasets for Phase 2."""

from _bootstrap import ensure_repo_paths

ensure_repo_paths()

from machine_learning.ingestion.inspect_public_datasets import inspect_downloaded_datasets
from machine_learning.ingestion.public_datasets import download_public_datasets


def main() -> int:
    manifest = download_public_datasets()
    print("=== Download Summary ===")
    for key, info in manifest["datasets"].items():
        print(f"- {key}: {info['download_status']} (error={info['error']})")

    report = inspect_downloaded_datasets()
    print("\n=== Inspection Summary ===")
    for key, info in report["datasets"].items():
        print(
            f"- {key}: total_rows={info['total_rows']}, "
            f"files={len(info['files_inspected'])}, errors={len(info['errors'])}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
