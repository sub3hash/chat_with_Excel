"""Web app: ADK's own FastAPI server, plus the web page and file upload."""
import logging
import os
from pathlib import Path, PurePosixPath
from typing import Literal

from fastapi import HTTPException, UploadFile
from fastapi.responses import FileResponse
from google.adk.cli.fast_api import get_fast_api_app

from load import DATA_DIR, FS, load
from matrix_agent.agent import clear_catalog

ROOT = Path(__file__).parent
# ADK refuses chat requests from addresses it does not know. Localhost and Cloud Run work as they are.
# Cloud Shell sets WEB_HOST. For any other address, list it in ALLOW_ORIGINS, separated by commas.
origins = [o.strip().rstrip("/") for o in os.getenv("ALLOW_ORIGINS", "").split(",") if o.strip()]
if os.getenv("WEB_HOST"):
    origins.append(f"https://8080-{os.environ['WEB_HOST']}")

app = get_fast_api_app(agents_dir=str(ROOT), web=False, auto_create_session=True,
                       session_service_uri=os.getenv("SESSION_URI"), allow_origins=origins or None,
                       bind_host="0.0.0.0" if os.getenv("K_SERVICE") else "127.0.0.1")


@app.get("/")
def home():
    return FileResponse(ROOT / "index.html")


@app.post("/upload/{folder}")
def upload(folder: Literal["mother_matrix", "av"], file: UploadFile):
    name, content = PurePosixPath(file.filename.replace("\\", "/")).name, file.file.read()
    if not name.lower().endswith(".xlsx"):
        raise HTTPException(400, f"{name} is not an .xlsx file.")
    try:
        load(folder, name, content)
    except Exception as exc:
        logging.exception("Could not load %s", name)
        raise HTTPException(422, f"{name} could not be loaded: {exc}") from exc
    clear_catalog()
    FS.makedirs(f"{DATA_DIR}/{folder}", exist_ok=True)
    FS.pipe_file(f"{DATA_DIR}/{folder}/{name}", content)
    return {"loaded": name}
