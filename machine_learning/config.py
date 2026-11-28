"""Shared filesystem path configuration for machine_learning pipelines."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ML_ROOT = PROJECT_ROOT / "machine_learning"
DATASETS_DIR = ML_ROOT / "datasets"
RAW_DATA_DIR = DATASETS_DIR / "raw"
PROCESSED_DATA_DIR = DATASETS_DIR / "processed"
SYNTHETIC_DATA_DIR = DATASETS_DIR / "synthetic"
SAVED_MODELS_DIR = ML_ROOT / "saved_models"
DOCS_DIR = PROJECT_ROOT / "docs"
