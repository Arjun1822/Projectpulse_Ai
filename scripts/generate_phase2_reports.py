"""Run Phase 2 synthetic quality audit and generate EDA markdown report."""

from _bootstrap import ensure_repo_paths

ensure_repo_paths()

from machine_learning.evaluation.eda_report import generate_phase2_eda_markdown
from machine_learning.ingestion.quality_audit import run_audit_from_disk


def main() -> int:
    audit = run_audit_from_disk()
    print(f"Synthetic quality audit overall_passed={audit['overall_passed']}")
    if not audit["overall_passed"]:
        print(audit)
        return 1
    generate_phase2_eda_markdown()
    print("Generated docs/PHASE2_EDA_REPORT.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
