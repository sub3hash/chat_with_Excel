import os
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.update(BACKEND="local", LOCAL_DATA_DIR=tempfile.mkdtemp(), BEHIND_IAP="",
                  GOOGLE_API_KEY="test-only")  # The tests replace the model, so nothing is sent.

import pytest  # noqa: E402


@pytest.fixture
def data_dir():
    """A fresh copy of the sample files, already loaded."""
    from backend import config
    from backend.ingest import service
    for kind in ("mother_matrix", "av"):
        shutil.rmtree(config.LOCAL_DATA_DIR / kind, ignore_errors=True)
        shutil.copytree(ROOT / "sample" / kind, config.LOCAL_DATA_DIR / kind)
    service.sync()
    return config.LOCAL_DATA_DIR
