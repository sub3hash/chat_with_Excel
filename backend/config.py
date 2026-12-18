"""All settings, read from environment variables or the .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def _flag(name):
    return os.getenv(name, "").strip().lower() in ("1", "true", "yes")


# "local" uses folders and SQLite. "gcp" uses Cloud Storage, BigQuery and Firestore.
BACKEND = os.getenv("BACKEND", "local").strip().lower()
PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "")
BUCKET = os.getenv("GCS_BUCKET", "")
DATASET = os.getenv("BQ_DATASET", "product_matrix")
BQ_LOCATION = os.getenv("BQ_LOCATION", "asia-south1")
# A query that would read more than this is refused, which caps the cost of one question.
MAX_BYTES_BILLED = int(os.getenv("BQ_MAX_BYTES_BILLED", str(1024**3)))

LOCAL_DATA_DIR = Path(os.getenv("LOCAL_DATA_DIR") or ROOT / "data")
GEMINI_MODEL = os.getenv("GEMINI_MODEL") or "gemini-3.8-flash"
# Turn on only when Identity-Aware Proxy protects the app. It then supplies the user's name.
BEHIND_IAP = _flag("BEHIND_IAP")

if BACKEND not in ("local", "gcp"):
    raise RuntimeError('BACKEND must be "local" or "gcp".')
if BACKEND == "gcp" and not (PROJECT and BUCKET):
    raise RuntimeError("BACKEND=gcp needs GOOGLE_CLOUD_PROJECT and GCS_BUCKET.")


def gemini_ready():
    if _flag("GOOGLE_GENAI_USE_VERTEXAI") or _flag("GOOGLE_GENAI_USE_ENTERPRISE"):
        return bool(PROJECT)
    return bool(os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"))
