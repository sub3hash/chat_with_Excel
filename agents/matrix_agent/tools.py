"""The agent's tools. They are read-only, and AV data is reachable only through the mother matrix."""
import asyncio
import functools
import logging

from backend.data import repository as repo

MAX_ROWS = 50
log = logging.getLogger(__name__)


def _tool(function):
    """Run the query in a thread, and give the agent readable errors that it can act on."""
    @functools.wraps(function)
    async def run(*args, **kwargs):
        try:
            return await asyncio.to_thread(function, *args, **kwargs)
        except repo.DataError as exc:
            return {"error": str(exc)}
        except Exception:
            log.exception("Tool %s failed", function.__name__)
            return {"error": "The database could not be read. Tell the user to try again."}
    return run


def _source(row):
    return f"{row['file_id']}>{row['sheet']}"


def _describe(section):
    return {"product_class": section.matrix_row["product_class"],
            "matrix_row": section.matrix_row["excel_row"],
            "file": section.file["name"], "source": section.source,
            "first_row": section.first_row, "last_row": section.last_row}


@_tool
def list_categories() -> dict:
    """List every product segment with its product classes."""
    segments = {}
    rows = repo.matrix()
    for r in rows:
        segments.setdefault(r["segment"] or "(empty)", []).append(r["product_class"])
    return {"product_class_count": len(rows),
            "segments": [{"segment": s, "count": len(c), "product_classes": c} for s, c in segments.items()]}


@_tool
def find_category(product_class: str = "", segment: str = "", frequency: str = "") -> dict:
    """Search the mother matrix. This is the first step for every question about a product.

    Args:
        product_class: Product class, for example "Dryers". Optional.
        segment: Product segment, for example "Laundry". Optional.
        frequency: Frequency, for example "Monthly". Optional.
    """
    rows = repo.matrix()
    for field, text in (("product_class", product_class), ("segment", segment), ("frequency", frequency)):
        rows = repo.match(rows, [field], text)
    return {"count": len(rows), "truncated": len(rows) > 100, "rows": [{
        "product_class": r["product_class"], "segment": r["segment"], "frequency": r["frequency"],
        "index_row": r["index_row"], "av_link": r["av_link"],
        "av_file_found": bool(r["av_file_id"] and repo.get_file(r["av_file_id"])),
        "source": _source(r), "excel_row": r["excel_row"]} for r in rows[:100]]}


@_tool
def open_av_file(product_class: str, sheet: str = "") -> dict:
    """Follow the link in the mother matrix and open the AV file of one product class.

    Args:
        product_class: Exact product class from find_category.
        sheet: Sheet name, only needed when the file has several sheets.
    """
    section = repo.open_section(product_class, sheet)
    total, rows = repo.av_rows(section, limit=5)
    return {**_describe(section), "row_count": total,
            "columns": [{"name": c["label"], "type": c["type"]} for c in section.sheet["columns"]],
            "sheets": [s["name"] for s in section.file["sheets"]], "first_rows": rows}


@_tool
def get_av_rows(product_class: str, conditions: list[str] = [], sort_by: str = "",
                descending: bool = True, limit: int = 25, sheet: str = "") -> dict:
    """Get rows for one product class from its AV file.

    Args:
        product_class: Exact product class from find_category.
        conditions: Filters that must all be true, such as "Attribute = Capacity" or
            "Product Count >= 100". Operators: = != > >= < <= and ~ (contains).
        sort_by: Column to sort by. Leave empty to keep the Excel order.
        descending: Largest first when sort_by is given.
        limit: How many rows to return, up to 50.
        sheet: Sheet name, only needed when the file has several sheets.
    """
    section = repo.open_section(product_class, sheet)
    total, rows = repo.av_rows(section, conditions, sort_by, descending, max(1, min(limit, MAX_ROWS)))
    return {**_describe(section), "count": total, "truncated": total > len(rows), "rows": rows}


@_tool
def summarize_av_rows(product_class: str, operation: str, value_column: str = "", group_by: str = "",
                      conditions: list[str] = [], sheet: str = "") -> dict:
    """Calculate a total, average, minimum, maximum or count for one product class.

    Args:
        product_class: Exact product class from find_category.
        operation: One of count, sum, average, min, max.
        value_column: The number column to calculate. Not needed for count.
        group_by: Column to split the result by. Results are ranked from high to low.
        conditions: Filters, written as in get_av_rows.
        sheet: Sheet name, only needed when the file has several sheets.
    """
    section = repo.open_section(product_class, sheet)
    groups = repo.av_summary(section, operation, value_column, group_by, conditions, MAX_ROWS)
    for g in groups:
        rows = sorted(int(n) for n in g["excel_rows"].split(",")) if g["excel_rows"] else []
        g["excel_rows"] = ",".join(map(str, rows)) if len(rows) <= 30 else f"{rows[0]}-{rows[-1]}"
    return {**_describe(section), "operation": operation, "value_column": value_column,
            "truncated": len(groups) == MAX_ROWS, "groups": groups}


@_tool
def search_all_av_files(text: str) -> dict:
    """Find text in every AV file, for questions such as "which products have a HEPA filter?".

    Args:
        text: The text to look for, for example "HEPA".
    """
    rows, more = repo.search_av(text)
    return {"count": len(rows), "truncated": more, "rows": [
        {"product_class": r["product_class"], "source": _source(r), "excel_row": r["excel_row"],
         "data": r["data"]} for r in rows]}


@_tool
def compare_categories(product_class: str = "", other_class: str = "", attribute: str = "") -> dict:
    """Read the cross category sheet to see how product classes compare on a shared attribute.

    Args:
        product_class: One product class. Optional.
        other_class: The class to compare it with. Order does not matter. Optional.
        attribute: The shared attribute, for example "Power". Optional.
    """
    rows = repo.match(repo.cross_category(), ["attribute"], attribute)
    for name in (product_class, other_class):
        rows = repo.match(rows, ["class_1", "class_2"], name)
    keep = ("attribute", "class_1", "class_2", "relationship", "remarks", "excel_row")
    return {"count": len(rows), "truncated": len(rows) > MAX_ROWS,
            "rows": [{**{k: r[k] for k in keep}, "source": _source(r)} for r in rows[:MAX_ROWS]]}


TOOLS = [list_categories, find_category, open_av_file, get_av_rows, summarize_av_rows,
         search_all_av_files, compare_categories]
