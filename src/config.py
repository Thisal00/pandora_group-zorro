"""Project paths and ingestion defaults."""

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
REJECTED_DATA_DIR = DATA_DIR / "rejected"

SUPPORTED_EXTENSIONS = frozenset({".pdf", ".docx", ".txt", ".csv"})
DEFAULT_SAMPLE_SIZE = 3

