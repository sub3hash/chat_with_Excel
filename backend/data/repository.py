"""Every query the app makes. Nothing else in the project contains SQL."""
import json
import re
import time
from dataclasses import dataclass

from .warehouse import get_warehouse

CACHE_SECONDS = 60
_cache = {}


class DataError(ValueError):
    """A request the data cannot satisfy. The message helps the agent to correct itself."""


def clear_cache():
    _cache.clear()


def _cached(key, load):
    """The matrix and file list are small and read on every question, so keep them briefly."""
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
        return hit[1]
    value = load()
    _cache[key] = (time.monotonic(), value)
    return value


def _query(sql, **params):
    return get_warehouse().query(sql, **params)


# ---------- Files and the mother matrix ----------

def list_files():
    def load():
        found = _query("SELECT * FROM files ORDER BY kind DESC, name")
        for f in found:
            f["sheets"], f["warnings"] = json.loads(f["sheets"]), json.loads(f["warnings"])
        return found
    return _cached("files", load)


def get_file(file_id):
    return next((f for f in list_files() if f["file_id"] == file_id), None)


def matrix():
    return _cached("matrix", lambda: _query("SELECT * FROM mother_matrix ORDER BY file_id, excel_row"))


def cross_category():
    return _cached("cross", lambda: _query("SELECT * FROM cross_category ORDER BY file_id, excel_row"))


def match(rows, fields, text):
    """Exact matches win, so "Dryers" does not return "Hair Dryers"."""
    q = (text or "").strip().lower()
    if not q:
        return rows
    exact = [r for r in rows if any((r[f] or "").lower() == q for f in fields)]
    return exact or [r for r in rows if any(q in (r[f] or "").lower() for f in fields)]


# ---------- Following the link from the matrix to an AV file ----------

@dataclass
class Section:
    """The part of an AV sheet that belongs to one product class."""
    matrix_row: dict
    file: dict
    sheet: dict
    first_row: int
    last_row: int

    @property
    def source(self):
        return f"{self.file['file_id']}>{self.sheet['name']}"


def section_for(row):
    """Index Row says where a class starts. It ends where the next class in the same file starts."""
    file = get_file(row["av_file_id"]) if row["av_file_id"] else None
    if file is None:
        return None
    sheet = file["sheets"][0]
    first, last = sheet["first_row"], sheet["last_row"]
    start = row["index_row"]
    # With several sheets we cannot tell which one the index row means, so use the whole sheet.
    if len(file["sheets"]) == 1 and start and start <= last:
        later = [r["index_row"] for r in matrix()
                 if r["av_file_id"] == row["av_file_id"] and (r["index_row"] or 0) > start]
        first = max(first, start)
        last = min([last, *(n - 1 for n in later)])
    return Section(row, file, sheet, first, last)


def open_section(product_class, sheet=""):
    """Mother matrix, then link, then AV file. Raises DataError with the reason if a step fails."""
    found = match(matrix(), ["product_class"], product_class)
    if not product_class.strip() or not found:
        raise DataError(f'"{product_class}" is not in the mother matrix. Use find_category to see the names.')
    names = sorted({r["product_class"] for r in found})
    if len(names) > 1:
        raise DataError(f"Several classes match: {', '.join(names[:20])}. Use one exact name.")
    row = found[0]
    section = section_for(row)
    if section is None:
        raise DataError(f"The mother matrix links {row['product_class']} to "
                        f"{row['av_link'] or 'no file'}, but that file is not in the AV directory.")
    if sheet.strip():
        chosen = next((s for s in section.file["sheets"] if s["name"].lower() == sheet.strip().lower()), None)
        if chosen is None:
            options = ", ".join(s["name"] for s in section.file["sheets"])
            raise DataError(f'There is no sheet "{sheet}". Sheets: {options}.')
        if chosen is not section.sheet:
            section = Section(row, section.file, chosen, chosen["first_row"], chosen["last_row"])
    return section


# ---------- Reading AV rows ----------

def _column(section, name):
    wanted = name.strip().lower()
    for c in section.sheet["columns"]:
        if wanted in (c["key"], c["label"].lower()):
            return c
    options = ", ".join(c["label"] for c in section.sheet["columns"])
    raise DataError(f'There is no column "{name}". Columns: {options}.')


def _value(column):
    # Keys contain only a-z, 0-9 and _ (see parser._keys), so this is safe inside SQL.
    if not re.fullmatch(r"[a-z][a-z0-9_]*", column["key"]):
        raise DataError("Unsupported column name.")
    return f"JSON_VALUE(data, '$.{column['key']}')"


def _number(column):
    return f"SAFE_CAST({_value(column)} AS FLOAT64)"


def _where(section, conditions):
    """Turn conditions such as "Attribute = Capacity" into SQL with parameters."""
    clauses = ["file_id = @file_id", "sheet = @sheet", "excel_row BETWEEN @first_row AND @last_row"]
    params = {"file_id": section.file["file_id"], "sheet": section.sheet["name"],
              "first_row": section.first_row, "last_row": section.last_row}
    for i, text in enumerate(conditions or []):
        parts = re.fullmatch(r"\s*(.+?)\s*(!=|>=|<=|=|>|<|~)\s*(.+?)\s*", text, re.S)
        if not parts:
            raise DataError(f'Cannot read the condition "{text}". Write it like "Unit = kg".')
        name, op, value = parts.groups()
        column, p = _column(section, name), f"p{i}"
        try:
            number = float(value)
        except ValueError:
            number = None
        if op == "~":
            clauses.append(f"INSTR(LOWER({_value(column)}), @{p}) > 0")
            params[p] = value.lower()
        elif number is not None and (column["type"] == "number" or op not in ("=", "!=")):
            clauses.append(f"{_number(column)} {op} @{p}")
            params[p] = number
        else:
            clauses.append(f"LOWER({_value(column)}) {op} @{p}")
            params[p] = value.lower()
    return " AND ".join(clauses), params


def av_rows(section, conditions=None, sort_by="", descending=True, limit=50):
    where, params = _where(section, conditions)
    order = "excel_row"
    if sort_by.strip():
        column = _column(section, sort_by)
        expression = _number(column) if column["type"] == "number" else _value(column)
        order = f"{expression} {'DESC' if descending else 'ASC'}, excel_row"
    total = _query(f"SELECT COUNT(*) AS n FROM av_rows WHERE {where}", **params)[0]["n"]
    rows = _query(f"SELECT excel_row, data FROM av_rows WHERE {where} ORDER BY {order} LIMIT {int(limit)}",
                  **params) if total else []
    return total, [{"excel_row": r["excel_row"], **json.loads(r["data"])} for r in rows]


OPERATIONS = {"count": "COUNT(*)", "sum": "SUM({})", "average": "AVG({})", "min": "MIN({})", "max": "MAX({})"}


def av_summary(section, operation, value_column="", group_by="", conditions=None, limit=50):
    """Calculate in the database, so that the model never does arithmetic itself."""
    if operation not in OPERATIONS:
        raise DataError(f"operation must be one of: {', '.join(OPERATIONS)}.")
    where, params = _where(section, conditions)
    number = "NULL"
    if operation != "count":
        column = _column(section, value_column)
        if column["type"] != "number":
            raise DataError(f"{column['label']} is not a number column, so it cannot be used for {operation}.")
        number = _number(column)
        where += f" AND {number} IS NOT NULL"
    label = _value(_column(section, group_by)) if group_by.strip() else "'All rows'"
    found = _query(
        f"SELECT label, {OPERATIONS[operation].format('number')} AS result, COUNT(*) AS row_count, "
        "STRING_AGG(CAST(excel_row AS STRING), ',') AS excel_rows "
        f"FROM (SELECT {label} AS label, {number} AS number, excel_row FROM av_rows WHERE {where}) AS picked "
        f"GROUP BY label ORDER BY result DESC, label LIMIT {int(limit)}", **params)
    for r in found:
        if isinstance(r["result"], float):
            r["result"] = round(r["result"], 4)
    return found


def search_av(text, limit=40):
    """Look for text in every AV file."""
    q = text.strip().lower()
    if not q:
        raise DataError("Give some text to search for.")
    rows = _query("SELECT file_id, sheet, excel_row, data FROM av_rows WHERE INSTR(search_text, @q) > 0 "
                  f"ORDER BY file_id, sheet, excel_row LIMIT {int(limit) + 1}", q=q)
    sections = [s for s in map(section_for, matrix()) if s]
    for r in rows:
        r["product_class"] = next((
            s.matrix_row["product_class"] for s in sections
            if s.file["file_id"] == r["file_id"] and s.sheet["name"] == r["sheet"]
            and s.first_row <= r["excel_row"] <= s.last_row), None)
    return rows[:limit], len(rows) > limit


# ---------- For the workbook pane ----------

MATRIX_VIEW = {"segment": "Product Segment", "product_class": "Product Class", "av_link": "Link to AV",
               "frequency": "Frequency", "index_row": "Index Row"}
CROSS_VIEW = {"attribute": "Attribute", "class_1": "Product Class 1", "class_2": "Product Class 2",
              "relationship": "Relationship", "remarks": "Remarks"}


def view_sheets(file_id):
    """Returns the sheets of a file and their columns, or None if the file is unknown."""
    file = get_file(file_id)
    if file is None:
        return None
    if file["kind"] == "av":
        return [{"name": s["name"], "columns": s["columns"], "total": s["rows"]} for s in file["sheets"]]
    sheets = []
    for rows, view in ((matrix(), MATRIX_VIEW), (cross_category(), CROSS_VIEW)):
        mine = [r for r in rows if r["file_id"] == file_id]
        if mine:
            sheets.append({"name": mine[0]["sheet"], "total": len(mine),
                           "columns": [{"key": k, "label": v} for k, v in view.items()]})
    return sheets


def view_rows(file_id, sheet, start, limit):
    file = get_file(file_id)
    if file is None:
        return None
    if file["kind"] == "av":
        rows = _query("SELECT excel_row, data FROM av_rows WHERE file_id = @file_id AND sheet = @sheet "
                      f"AND excel_row >= @start ORDER BY excel_row LIMIT {int(limit)}",
                      file_id=file_id, sheet=sheet, start=start)
        return [{"row": r["excel_row"], "values": json.loads(r["data"])} for r in rows]
    out = []
    for rows, view in ((matrix(), MATRIX_VIEW), (cross_category(), CROSS_VIEW)):
        for r in rows:
            if r["file_id"] == file_id and r["sheet"] == sheet and r["excel_row"] >= start:
                item = {"row": r["excel_row"], "values": {k: r[k] for k in view}}
                section = section_for(r) if view is MATRIX_VIEW else None
                if section:
                    item["link"] = {"file_id": section.file["file_id"], "sheet": section.sheet["name"],
                                    "first": section.first_row, "last": section.last_row}
                out.append(item)
    return out[:limit]


def problems():
    """Broken steps between the mother matrix and the AV directory."""
    found, missing = [], {}
    for r in matrix():
        if r["av_file_id"] and get_file(r["av_file_id"]) is None:
            missing.setdefault(r["av_link"] or r["av_file_id"], []).append(r["product_class"] or "(empty)")
    for name, classes in missing.items():
        shown = ", ".join(classes[:4]) + (f" and {len(classes) - 4} more" if len(classes) > 4 else "")
        found.append(f"{name} is not in the AV directory. It is needed for {shown}.")
    # If the AV file names its classes, check that each index row opens the right one.
    starts = {(r["file_id"], r["sheet"], r["excel_row"]): r["product_class"] for r in _cached(
        "starts", lambda: _query(
            "SELECT DISTINCT a.file_id, a.sheet, a.excel_row, "
            "JSON_VALUE(a.data, '$.product_class') AS product_class "
            "FROM av_rows AS a JOIN mother_matrix AS m "
            "ON a.file_id = m.av_file_id AND a.excel_row = m.index_row"))}
    for r in matrix():
        section = section_for(r)
        if not section or r["index_row"] is None:
            continue
        actual = starts.get((section.file["file_id"], section.sheet["name"], r["index_row"]))
        if actual and r["product_class"] and actual.strip().lower() != r["product_class"].strip().lower():
            found.append(f"Mother Matrix row {r['excel_row']}: index row {r['index_row']} in "
                         f"{section.file['name']} belongs to {actual}, not {r['product_class']}.")
    return found
