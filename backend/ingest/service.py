"""Keeps the database in step with the two directories. Only changed files are read."""
import datetime as dt
import json
import logging
import threading

from ..data import repository
from ..data.warehouse import get_warehouse
from ..storage import DIRECTORIES, get_storage
from .parser import ParseError, parse_av, parse_mother_matrix

log = logging.getLogger(__name__)
_lock = threading.Lock()


def _file_id(kind, name):
    return f"{kind}/{name.lower()}"


def _to_rows(kind, name, version, content):
    """Parse one file into rows for each table."""
    file_id = _file_id(kind, name)
    out = {"mother_matrix": [], "cross_category": [], "av_rows": []}
    sheets, warnings = [], []
    if kind == "mother_matrix":
        out["mother_matrix"], out["cross_category"], warnings = parse_mother_matrix(content)
    else:
        sheets, out["av_rows"] = parse_av(content)
        for row in out["av_rows"]:
            row["search_text"] = " | ".join(str(v) for v in row["data"].values()).lower()
            row["data"] = json.dumps(row["data"], ensure_ascii=False)
    for rows in out.values():
        for row in rows:
            row["file_id"] = file_id
    out["files"] = [{
        "file_id": file_id, "kind": kind, "name": name, "version": version,
        "sheets": json.dumps(sheets, ensure_ascii=False),
        "warnings": json.dumps(warnings, ensure_ascii=False),
        "row_count": sum(len(r) for r in out.values()),
        "ingested_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}]
    return out


def check(kind, content):
    """Raises ParseError if the file cannot be used."""
    (parse_mother_matrix if kind == "mother_matrix" else parse_av)(content)


def sync():
    """Load new and changed files, and drop files that were removed from the directories."""
    with _lock:
        repository.clear_cache()
        storage = get_storage()
        stored = {f["file_id"]: f["version"] for f in repository.list_files()}
        loaded, failed, present = [], [], set()
        changed, rows = [], {}
        for kind in DIRECTORIES:
            for name, version in storage.list(kind).items():
                file_id = _file_id(kind, name)
                if file_id in present:
                    failed.append({"name": name, "error": "Another file has the same name in different capitals."})
                    continue
                present.add(file_id)
                if stored.get(file_id) == version:
                    continue
                try:
                    parsed = _to_rows(kind, name, version, storage.read(kind, name))
                except ParseError as exc:
                    failed.append({"name": name, "error": str(exc)})
                    if file_id in stored:
                        changed.append(file_id)  # Do not keep answering from the old version.
                    continue
                changed.append(file_id)
                loaded.append(name)
                for table, new in parsed.items():
                    rows.setdefault(table, []).extend(new)
        removed = [i for i in stored if i not in present]
        if changed or removed:
            get_warehouse().replace(changed + removed, rows)
            repository.clear_cache()
        log.info("Sync: %d loaded, %d removed, %d failed", len(loaded), len(removed), len(failed))
        return {"loaded": loaded, "removed": len(removed), "failed": failed}


if __name__ == "__main__":
    result = sync()
    print(f"Loaded {len(result['loaded'])} files, removed {result['removed']}.")
    for item in result["failed"]:
        print(f"Not loaded: {item['name']}: {item['error']}")
    for problem in repository.problems():
        print(f"Check: {problem}")
