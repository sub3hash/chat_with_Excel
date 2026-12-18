"""Web app: ADK's own FastAPI server, plus the web page and file upload."""
import logging
import os
from pathlib import Path, PurePosixPath
from typing import Literal

from fastapi import HTTPException, UploadFile
from fastapi.responses import FileResponse
from google.adk.cli.fast_api import get_fast_api_app

from load import DATA_DIR, FS, load

ROOT = Path(__file__).parent
app = get_fast_api_app(agents_dir=str(ROOT), web=False, auto_create_session=True,
                       session_service_uri=os.getenv("SESSION_URI"),
                       # Cloud Run sets K_SERVICE. ADK then accepts requests from the app's own address.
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
    FS.makedirs(f"{DATA_DIR}/{folder}", exist_ok=True)
    FS.pipe_file(f"{DATA_DIR}/{folder}/{name}", content)
    return {"loaded": name}
