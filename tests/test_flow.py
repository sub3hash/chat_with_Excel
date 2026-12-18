"""Mother matrix, then link, then AV file, then calculation."""
import asyncio
from io import BytesIO

import pytest
from openpyxl import Workbook, load_workbook

from agents.matrix_agent import tools
from backend.data import repository
from backend.ingest import parser, service


def call(tool, *args, **kwargs):
    return asyncio.run(tool(*args, **kwargs))


def edit(path, change):
    wb = load_workbook(path)
    change(wb)
    wb.save(path)


def test_every_class_opens_its_own_rows(data_dir):
    assert len(repository.matrix()) == 34 and repository.problems() == []
    for row in repository.matrix():
        found = call(tools.get_av_rows, row["product_class"], limit=50)
        assert {r["product_class"] for r in found["rows"]} == {row["product_class"]}


def test_names_and_filters(data_dir):
    assert call(tools.find_category, "dryers")["count"] == 1
    assert {r["frequency"] for r in call(tools.find_category, frequency="yearly")["rows"]} == {"Yearly"}
    assert call(tools.find_category, "spaceship")["count"] == 0
    assert "Several classes" in call(tools.open_av_file, "hair")["error"]
    assert "Columns:" in call(tools.get_av_rows, "Dryers", ["Nope = 1"])["error"]
    assert "not a number" in call(tools.summarize_av_rows, "Dryers", "sum", "Unit")["error"]
    rows = call(tools.get_av_rows, "Televisions", ["Product Count >= 50", "Attribute ~ size"])["rows"]
    assert rows and all(r["product_count"] >= 50 and r["attribute"] == "Screen Size" for r in rows)


def test_totals_match_the_excel_file(data_dir):
    ws = load_workbook(data_dir / "av" / "AV_Laundry.xlsx").active
    expected = {}
    for name, attribute, value, _, _, count, *_ in ws.iter_rows(min_row=2, values_only=True):
        if name == "Washing Machines" and attribute == "Capacity":
            expected[value] = count
    result = call(tools.summarize_av_rows, "Washing Machines", "sum", "Product Count", "Value",
                  ["Attribute = Capacity"])
    assert {g["label"]: g["result"] for g in result["groups"]} == expected
    assert [g["result"] for g in result["groups"]] == sorted(expected.values(), reverse=True)
    for g in result["groups"]:
        assert ws.cell(int(g["excel_rows"]), 6).value == g["result"]


def test_search_and_compare(data_dir):
    found = call(tools.search_all_av_files, "hepa")
    assert {r["product_class"] for r in found["rows"]} == {"Air Purifiers", "Vacuum Cleaners"}
    assert call(tools.compare_categories, "Dryers", "Washing Machines", "Capacity")["count"] == 1


def test_conditions_cannot_inject_sql(data_dir):
    before = len(repository.matrix())
    result = call(tools.get_av_rows, "Dryers", ["Unit = x' OR 1=1; DROP TABLE av_rows; --"])
    assert result["count"] == 0
    assert "error" in call(tools.get_av_rows, "Dryers", ["x') OR (1 = 1"])
    repository.clear_cache()
    assert len(repository.matrix()) == before


def test_sync_only_loads_changes(data_dir):
    assert service.sync() == {"loaded": [], "removed": 0, "failed": []}
    edit(data_dir / "av" / "AV_Laundry.xlsx", lambda wb: wb.active.__setitem__("F2", 12345))
    assert service.sync()["loaded"] == ["AV_Laundry.xlsx"]
    top = call(tools.get_av_rows, "Washing Machines", sort_by="Product Count", limit=1)
    assert top["rows"][0]["product_count"] == 12345


def test_missing_file_and_wrong_index_row_are_reported(data_dir):
    (data_dir / "av" / "AV_Home_Care.xlsx").unlink()
    edit(data_dir / "mother_matrix" / "Mother_Matrix.xlsx", lambda wb: wb["Mother Matrix"].__setitem__("E2", 3))
    edit(data_dir / "av" / "AV_Kitchen_Appliances.xlsx", lambda wb: wb.active.__setitem__("A3", "Ovens"))
    assert service.sync()["removed"] == 1
    problems = " ".join(repository.problems())
    assert "AV_Home_Care.xlsx is not in the AV directory" in problems
    assert "belongs to Ovens" in problems
    assert "not in the AV directory" in call(tools.open_av_file, "Robot Vacuums")["error"]


def test_av_parser_accepts_other_layouts():
    wb = Workbook()
    ws = wb.active
    ws.append(["Quarterly report"])
    ws.append([])
    ws.append(["Region", "Net Sales (₹)", "Net Sales (₹)", None])
    ws.append(["North", 10.5, 2, "note"])
    ws.append(["South", 7, "n/a", None])
    wb.create_sheet("Empty")
    out = BytesIO()
    wb.save(out)
    sheets, rows = parser.parse_av(out.getvalue())
    assert [(c["key"], c["type"]) for c in sheets[0]["columns"]] == [
        ("region", "text"), ("net_sales", "number"), ("net_sales_2", "text"), ("column_4", "text")]
    assert len(sheets) == 1 and rows[0]["excel_row"] == 4 and rows[0]["data"]["net_sales"] == 10.5


@pytest.mark.parametrize("text, target, expected", [
    ("AV_X.xlsx", None, "AV_X.xlsx"),
    ("Open", "../av/AV%20Home.xlsx", "AV Home.xlsx"),
    ("Open", r"C:\data\av\AV_X.xlsx", "AV_X.xlsx"),
    ("Open", "https://x.sharepoint.com/_layouts/15/Doc.aspx?sourcedoc=1&file=AV_X.xlsx&action=default", "AV_X.xlsx"),
    ("AV_X", None, "AV_X.xlsx"),
    (None, None, None),
])
def test_link_formats(text, target, expected):
    assert parser.link_to_file(text, target) == expected
