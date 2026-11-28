"""CLI entrypoint to execute Phase 3 data cleaning and report generation."""

import json

from _bootstrap import ensure_repo_paths

ensure_repo_paths()

from machine_learning.evaluation.phase3_report import generate_phase3_report_markdown
from machine_learning.preprocessing.pipeline import run_phase3_cleaning_pipeline


def main() -> int:
    agg = run_phase3_cleaning_pipeline()
    generate_phase3_report_markdown()
    print(json.dumps(agg["summary"], indent=2))
    print("Generated docs/PHASE3_CLEANING_AND_EDA_REPORT.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
