from pathlib import PurePosixPath
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, UploadFile

from ..data import repository
from ..ingest import service
from ..ingest.parser import ParseError
from ..storage import get_storage, is_workbook

router = APIRouter(prefix="/api")
MAX_FILE_BYTES = 20 * 1024 * 1024


def _overview():
    keep = ("file_id", "kind", "name", "row_count", "ingested_at", "warnings")
    return {"files": [{k: f[k] for k in keep} for f in repository.list_files()],
            "problems": repository.problems()}


@router.get("/files")
def list_files():
    return _overview()


@router.post("/sync")
def sync():
    """Load changes that were made directly in the two directories."""
    return {**service.sync(), **_overview()}


@router.post("/files/{kind}")
def upload(kind: Literal["mother_matrix", "av"], files: list[UploadFile]):
    """Check each file, save the good ones in the directory, then load them."""
    rejected = []
    for file in files:
        name = PurePosixPath((file.filename or "").replace("\\", "/")).name
        if not is_workbook(name):
            rejected.append({"name": name or "File", "error": "Only .xlsx and .xlsm files can be used."})
            continue
        content = file.file.read(MAX_FILE_BYTES + 1)
        if len(content) > MAX_FILE_BYTES:
            rejected.append({"name": name, "error": "The file is larger than 20 MB."})
            continue
        try:
            service.check(kind, content)
        except ParseError as exc:
            rejected.append({"name": name, "error": str(exc)})
            continue
        # Reuse the stored spelling, so "AV_x.xlsx" and "av_X.xlsx" stay one file.
        stored = {n.lower(): n for n in get_storage().list(kind)}
        get_storage().write(kind, stored.get(name.lower(), name), content)
    result = service.sync()
    names = {r["name"] for r in rejected}
    result["failed"] = rejected + [f for f in result["failed"] if f["name"] not in names]
    return {**result, **_overview()}


@router.get("/sheets")
def sheets(file_id: str):
    found = repository.view_sheets(file_id)
    if found is None:
        raise HTTPException(404, "File not found.")
    return found


@router.get("/rows")
def rows(file_id: str, sheet: str, start: int = Query(1, ge=1), limit: int = Query(1000, ge=1, le=2000)):
    found = repository.view_rows(file_id, sheet, start, limit)
    if found is None:
        raise HTTPException(404, "File not found.")
    return found
