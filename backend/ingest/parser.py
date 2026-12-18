"""Turns workbooks into plain rows. Every row keeps its Excel row number."""
import datetime as dt
import re
import zipfile
from io import BytesIO
from urllib.parse import parse_qs, unquote, urlsplit

from openpyxl import load_workbook

from ..storage import EXTENSIONS

MAX_UNPACKED_BYTES = 300 * 1024 * 1024

# If your mother matrix uses other names, add them to these lists (lower case).
MATRIX_SHEETS = ["mother matrix", "mother_matrix"]
MATRIX_COLUMNS = {
    "segment": ["product segment", "segment"],
    "product_class": ["product class", "class"],
    "av_link": ["link to av", "av link", "av"],
    "frequency": ["frequency"],
    "index_row": ["index row", "row index", "index"],
}
CROSS_SHEETS = ["cross category", "cross-category", "cross_category"]
CROSS_COLUMNS = {
    "attribute": ["attribute"],
    "class_1": ["product class 1", "class 1"],
    "class_2": ["product class 2", "class 2"],
    "relationship": ["relationship"],
    "remarks": ["remarks"],
}


class ParseError(ValueError):
    """The workbook cannot be used. The message is safe to show to the user."""


def av_file_id(name):
    return f"av/{name.strip().lower()}"


def _norm(value):
    return re.sub(r"\s+", " ", str(value if value is not None else "")).strip().lower()


def _clean(value):
    """Keep numbers as numbers, make dates ISO text, and drop empty text."""
    if isinstance(value, dt.datetime) and value.time() == dt.time():
        value = value.date()
    if isinstance(value, (dt.date, dt.time)):
        return value.isoformat()
    if isinstance(value, dt.timedelta):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        return value.strip() or None
    return value


def _open(content):
    try:
        with zipfile.ZipFile(BytesIO(content)) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_UNPACKED_BYTES:
                raise ParseError("The workbook is too large once unpacked.")
        return load_workbook(BytesIO(content), data_only=True)
    except ParseError:
        raise
    except Exception as exc:
        raise ParseError("This is not a readable Excel file.") from exc


def _grid(ws):
    """Returns {row number: [values]} for non-empty rows. Merged cells repeat their value."""
    merged = {}
    for area in ws.merged_cells.ranges:
        value = ws.cell(area.min_row, area.min_col).value
        for r in range(area.min_row, area.max_row + 1):
            for c in range(area.min_col, area.max_col + 1):
                merged[r, c] = value
    grid = {}
    for r, row in enumerate(ws.iter_rows(values_only=True), 1):
        if any(v is not None for v in row):
            values = [_clean(merged.get((r, c), v)) for c, v in enumerate(row, 1)]
            if any(v is not None for v in values):
                grid[r] = values
    return grid


def link_to_file(text, target):
    """Work out which AV file a cell points to, from its hyperlink or its text."""
    candidates = []
    if target:
        url = urlsplit(target.replace("\\", "/"))
        # SharePoint links carry the name in ?file=
        candidates += parse_qs(url.query).get("file", [])
        candidates.append(unquote(url.path).rsplit("/", 1)[-1])
    if text:
        candidates.append(str(text).replace("\\", "/").rsplit("/", 1)[-1])
    for name in candidates:
        if name.strip().lower().endswith(EXTENSIONS):
            return name.strip()
    return f"{str(text).strip()}.xlsx" if text else None


def _named_table(ws, grid, columns):
    """Read a sheet whose columns we know by name."""
    missing = list(columns)
    for r in list(grid)[:15]:
        names = {_norm(v): i for i, v in enumerate(grid[r]) if v is not None}
        found = {f: next((names[a] for a in aliases if a in names), None)
                 for f, aliases in columns.items()}
        absent = [f for f, i in found.items() if i is None]
        if not absent:
            rows = []
            for n, values in grid.items():
                row = {f: values[i] for f, i in found.items()}
                if n > r and any(v is not None for v in row.values()):
                    rows.append({**row, "excel_row": n, "sheet": ws.title})
            return rows, found
        if len(absent) < len(missing):
            missing = absent
    wanted = ", ".join(columns[f][0].title() for f in missing)
    raise ParseError(f'Sheet "{ws.title}" is missing these columns: {wanted}')


def parse_mother_matrix(content):
    """Returns (matrix rows, cross category rows, warnings)."""
    wb = _open(content)
    by_name = {_norm(ws.title): ws for ws in wb.worksheets}
    ws = next((by_name[n] for n in MATRIX_SHEETS if n in by_name), None)
    if ws is None:
        raise ParseError('Sheet "Mother Matrix" was not found. '
                         f"Sheets in this file: {', '.join(wb.sheetnames)}")
    matrix, cols = _named_table(ws, _grid(ws), MATRIX_COLUMNS)
    if not matrix:
        raise ParseError("The Mother Matrix sheet has no data rows.")

    warnings, seen = [], set()
    for row in matrix:
        where = f"Mother Matrix row {row['excel_row']}"
        link = ws.cell(row["excel_row"], cols["av_link"] + 1).hyperlink
        name = link_to_file(row["av_link"], link.target if link else None)
        row["av_file_id"] = av_file_id(name) if name else None
        try:
            row["index_row"] = int(float(row["index_row"]))
        except (TypeError, ValueError, OverflowError):
            row["index_row"] = None
        for f in ("segment", "product_class", "av_link", "frequency"):
            row[f] = None if row[f] is None else str(row[f])
        key = (_norm(row["segment"]), _norm(row["product_class"]))
        if not all(key):
            warnings.append(f"{where}: product segment or class is empty.")
        elif key in seen:
            warnings.append(f"{where}: {row['product_class']} appears more than once.")
        seen.add(key)
        if not name:
            warnings.append(f"{where}: there is no link to an AV file.")

    cross = []
    ws = next((by_name[n] for n in CROSS_SHEETS if n in by_name), None)
    if ws is None:
        warnings.append("There is no Cross Category sheet, so classes cannot be compared.")
    else:
        cross, _ = _named_table(ws, _grid(ws), CROSS_COLUMNS)
        known = {k[1] for k in seen}
        for row in cross:
            for f in CROSS_COLUMNS:
                row[f] = None if row[f] is None else str(row[f])
            for f in ("class_1", "class_2"):
                if _norm(row[f]) not in known:
                    warnings.append(f"Cross Category row {row['excel_row']}: "
                                    f"{row[f] or '(empty)'} is not in the Mother Matrix.")
    return matrix, cross, warnings


def _keys(header, width):
    """Safe, unique keys such as "product_count", used inside SQL. The label stays for display."""
    keys, labels = [], []
    for i in range(width):
        label = header[i] if i < len(header) else None
        base = re.sub(r"[^a-z0-9]+", "_", str(label or "").lower()).strip("_")
        if not re.match(r"[a-z]", base):
            base = f"column_{i + 1}" + (f"_{base}" if base else "")
        key, n = base, 2
        while key in keys:
            key, n = f"{base}_{n}", n + 1
        keys.append(key)
        labels.append(str(label) if label is not None else f"Column {i + 1}")
    return keys, labels


def parse_av(content):
    """Reads any table layout. Returns (sheets, rows)."""
    sheets, rows = [], []
    for ws in _open(content).worksheets:
        grid = _grid(ws) if ws.sheet_state == "visible" else {}
        top = list(grid)[:15]
        if not top:
            continue
        # The header is the first row that is nearly as wide as the widest one, so titles are skipped.
        filled = {r: sum(v is not None for v in grid[r]) for r in top}
        header = next(r for r in top if filled[r] >= 0.6 * max(filled.values()))
        data = {r: v for r, v in grid.items() if r > header}
        if not data:
            continue
        width = max(len(v) for v in [grid[header], *data.values()])
        keys, labels = _keys(grid[header], width)
        columns = []
        for i, key in enumerate(keys):
            values = [v[i] for v in data.values() if i < len(v) and v[i] is not None]
            if not values:
                continue
            number = all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values)
            columns.append({"key": key, "label": labels[i], "type": "number" if number else "text"})
        used = {c["key"] for c in columns}
        for r, values in data.items():
            rows.append({"sheet": ws.title, "excel_row": r, "data": {
                k: v for k, v in zip(keys, values) if k in used and v is not None}})
        sheets.append({"name": ws.title, "columns": columns, "rows": len(data),
                       "first_row": min(data), "last_row": max(data)})
    if not sheets:
        raise ParseError("No table was found in this workbook.")
    return sheets, rows
