"""Creates the sample Excel files: one mother matrix and one AV file per product segment."""
import random
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sample_data import CLASSES, CROSS

OUT = Path(__file__).resolve().parents[1] / "sample"
FONT = "Arial"


def write(ws, header, rows, widths):
    ws.append(header)
    for row in rows:
        ws.append(row)
    for row in ws.iter_rows():
        for cell in row:
            cell.font = Font(name=FONT, size=10)
            cell.alignment = Alignment(vertical="top")
    for cell in ws[1]:
        cell.font = Font(name=FONT, size=10, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="125846")
    for i, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def main():
    rng = random.Random(7)
    for folder in ("mother_matrix", "av"):
        (OUT / folder).mkdir(parents=True, exist_ok=True)
    av, matrix = {}, []
    for segment, name, frequency, attributes in CLASSES:
        rows = av.setdefault(segment, [])
        file = f"AV_{segment.replace(' ', '_')}.xlsx"
        matrix.append([segment, name, file, frequency, len(rows) + 2])
        products = rng.randrange(60, 900, 10)
        for i, (attribute, values, unit) in enumerate(attributes):
            # Required attributes are filled in for nearly all products, optional ones for fewer.
            filled = round(products * (rng.uniform(0.94, 1) if i < 2 else rng.uniform(0.55, 0.95)))
            weights = [rng.uniform(1, 6) for _ in values]
            counts = [round(filled * w / sum(weights)) for w in weights]
            counts[0] += filled - sum(counts)
            for value, count in zip(values, counts):
                updated = date(2026, 12, 15) - timedelta(days=rng.randrange(0, 300))
                rows.append([name, attribute, value, unit, "Yes" if i < 2 else "No", count,
                             round(100 * count / products, 1), updated])

    for segment, rows in av.items():
        wb = Workbook()
        ws = wb.active
        ws.title = segment
        write(ws, ["Product Class", "Attribute", "Value", "Unit", "Mandatory", "Product Count",
                   "Share of Products (%)", "Last Updated"], rows, [24, 20, 22, 12, 12, 15, 22, 14])
        for row in ws.iter_rows(min_row=2, min_col=8, max_col=8):
            row[0].number_format = "yyyy-mm-dd"
        wb.save(OUT / "av" / f"AV_{segment.replace(' ', '_')}.xlsx")

    wb = Workbook()
    ws = wb.active
    ws.title = "Mother Matrix"
    write(ws, ["Product Segment", "Product Class", "Link to AV", "Frequency", "Index Row"],
          matrix, [24, 24, 30, 14, 12])
    for row in ws.iter_rows(min_row=2, min_col=3, max_col=3):
        row[0].hyperlink = f"../av/{row[0].value}"
        row[0].font = Font(name=FONT, size=10, color="0563C1", underline="single")
    write(wb.create_sheet("Cross Category"),
          ["Attribute", "Product Class 1", "Product Class 2", "Relationship", "Remarks"],
          CROSS, [20, 24, 24, 18, 56])
    wb.save(OUT / "mother_matrix" / "Mother_Matrix.xlsx")


if __name__ == "__main__":
    main()
