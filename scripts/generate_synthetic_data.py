"""Reproducible CLI runner for generating synthetic ProjectPulse AI datasets."""

import argparse
import json
from pathlib import Path

from _bootstrap import ensure_repo_paths

ensure_repo_paths()

from machine_learning.config import SYNTHETIC_DATA_DIR
from machine_learning.ingestion.synthetic_generator import (
    SyntheticGenerationConfig,
    generate_synthetic_datasets,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate synthetic software project data.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--num-projects", type=int, default=1200)
    parser.add_argument("--output-dir", type=Path, default=SYNTHETIC_DATA_DIR)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    cfg = SyntheticGenerationConfig(seed=args.seed, num_projects=args.num_projects)
    result = generate_synthetic_datasets(config=cfg, output_dir=args.output_dir)
    print(json.dumps(result["summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
