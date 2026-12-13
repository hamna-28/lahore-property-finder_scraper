from pathlib import Path
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

COLUMNS = [
    "Listing ID", "Listing URL", "Images", "Property Type", "Area", "Sub-Area", "Price (PKR)",
    "Bedrooms", "Bathrooms", "Area (Marla)", "Area (Sq Ft)", "Agency", "Agency ID",
    "Agency URL", "Contact Name", "Mobile", "WhatsApp", "Listing Tier",
    "Date Posted (PKT)", "Description", "Amenities", "Latitude", "Longitude", "Has Exact Location",
]
SHEET_NAME = "Lahore Properties For Sale"

def save_excel(rows, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    sorted_rows = sorted(
        rows,
        key=lambda row: (
            row.get("Date Posted (PKT)")
            if isinstance(row.get("Date Posted (PKT)"), datetime)
            else datetime.min
        ),
        reverse=True,
    )

    widths = {
        "Listing ID": 12, "Listing URL": 48, "Images": 60, "Property Type": 14, "Area": 22, "Sub-Area": 24,
        "Price (PKR)": 16, "Bedrooms": 10, "Bathrooms": 10, "Area (Marla)": 12,
        "Area (Sq Ft)": 12, "Agency": 32, "Agency ID": 14,
        "Agency URL": 45, "Contact Name": 22, "Mobile": 18, "WhatsApp": 18,
        "Listing Tier": 14, "Date Posted (PKT)": 20, "Description": 70,
        "Amenities": 70, "Latitude": 14, "Longitude": 14, "Has Exact Location": 18,
    }
    number_formats = {
        "Price (PKR)": "#,##0", "Area (Marla)": "0.0",
        "Area (Sq Ft)": "#,##0", "Date Posted (PKT)": "dd-mmm-yyyy hh:mm",
    }
    centered = {"Bedrooms", "Bathrooms", "Listing ID", "Listing Tier"}

    workbook = Workbook()
    ws = workbook.active
    ws.title = SHEET_NAME
    ws.append(COLUMNS)

    header_fill = PatternFill("solid", fgColor="1F3864")
    for idx, name in enumerate(COLUMNS, start=1):
        letter = get_column_letter(idx)
        ws.column_dimensions[letter].width = widths[name]
        header = ws.cell(row=1, column=idx)
        header.font = Font(name="Arial", bold=True, color="FFFFFF", size=10)
        header.fill = header_fill
        header.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for row in sorted_rows:
        values = []
        for name in COLUMNS:
            value = row.get(name)
            if name in {"Images", "Amenities"} and isinstance(value, (list, tuple)):
                value = "; ".join(map(str, value))
            values.append(value)
        ws.append(values)

    for row_num in range(2, len(sorted_rows) + 2):
        for idx, name in enumerate(COLUMNS, start=1):
            cell = ws.cell(row=row_num, column=idx)
            cell.font = Font(name="Arial", size=10)
            cell.alignment = Alignment(
                horizontal="center" if name in centered else None,
                vertical="center",
            )
            if name in number_formats:
                cell.number_format = number_formats[name]

    ws.row_dimensions[1].height = 28
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    workbook.save(path)

    return path
