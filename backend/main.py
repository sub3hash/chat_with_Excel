"""FastAPI app: the API and the web interface."""
import logging

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .api import chat, files

logging.basicConfig(level=logging.INFO)
FRONTEND = config.ROOT / "frontend"

app = FastAPI(title="Matrix Assistant")
app.include_router(files.router)
app.include_router(chat.router)
app.mount("/static", StaticFiles(directory=FRONTEND), name="static")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(FRONTEND / "index.html")
