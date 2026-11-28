"""Shared sys.path bootstrap helper for ProjectPulse AI CLI scripts."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"


def ensure_repo_paths() -> None:
    """Ensure repository root and backend/ are importable regardless of cwd."""
    for path in (str(ROOT_DIR), str(BACKEND_DIR)):
        if path not in sys.path:
            sys.path.insert(0, path)
