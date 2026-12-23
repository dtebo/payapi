"""Convert DCED's official statewide XLS register to a normalized CSV.

Install xlrd>=2,<3 separately for import; the Flask runtime needs only the CSV.
Usage: python scripts/import_pa_register.py data/pa_dced_official_2027.xls data/pa_local_2027.csv
"""
import csv
from datetime import datetime
from decimal import Decimal
import re
import sys

import xlrd

FIELDS = {
    "year": "Reporting Year",
    "county": "County",
    "municipality_id": "Municipality ID",
    "municipality": "Municipality",
    "school_district_id": "School District ID",
    "school_district": "School District Name",
    "nonresident_rate": "Municipal Nonresident EIT (percent)",
    "nonresident_effective_date": "Municipal Nonresident EIT Effective Date",
    "municipal_resident_rate": "Municipal Resident EIT (percent)",
    "municipal_resident_effective_date": "Municipal Resident EIT Effective Date",
    "school_eit_rate": "School District EIT (percent)",
    "school_eit_effective_date": "School District EIT Effective Date",
    "school_pit_rate": "School District PIT (percent)",
    "resident_rate": "Total Resident Income Tax (percent)",
    "municipal_eit_exemption_dollars": "Municipal EIT LIE (dollars)",
    "school_eit_exemption_dollars": "School District EIT LIE (dollars)",
    "municipal_lst_dollars": "Municipal LST (dollars)",
    "municipal_lst_effective_date": "Municipal LST Effective Date",
    "school_lst_dollars": "School District LST (dollars)",
    "school_lst_effective_date": "School District LST Effective Date",
    "total_lst_dollars": "Total LST (dollars)",
    "municipal_lst_exemption_dollars": "Municipal LST LIE (dollars)",
    "school_lst_exemption_dollars": "School District LST LIE (dollars)",
    "eit_collector": "EIT Collector",
    "municipal_lst_collector": "Municipal LST Collector",
    "school_lst_collector": "School District LST Collector",
    "psd": "PSD Code",
    "tax_collection_district": "Tax Collection District Name",
}


def normalize(value, field):
    if value == "":
        return ""  # Blank means unknown, not zero.
    if field.endswith("_rate"):
        return format(Decimal(str(value)) / Decimal("100"), "f")
    if field.endswith("_dollars"):
        return format(Decimal(str(value)).normalize(), "f")
    if field.endswith("_date"):
        return datetime.strptime(str(value), "%m/%d/%Y").date().isoformat()
    return str(value).strip()


def convert(source, destination):
    sheet = xlrd.open_workbook(source).sheet_by_index(0)
    header = {str(value).strip(): i for i, value in enumerate(sheet.row_values(1))}
    positions = {key: header[column] for key, column in FIELDS.items()}
    rows = []
    for i in range(2, sheet.nrows):
        row = {key: normalize(sheet.cell_value(i, position), key)
               for key, position in positions.items()}
        if not row["year"] or not re.fullmatch(r"[0-9]{6}", row["psd"]):
            raise ValueError(f"Missing or invalid year/PSD in row {i + 1}")
        rows.append(row)
    if not rows or len({r["year"] for r in rows}) != 1:
        raise ValueError("Expected one nonempty reporting year per workbook")
    with open(destination, "w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(FIELDS))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Imported {len(rows)} rows; year {rows[0]['year']}; {len({r['county'] for r in rows})} counties")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    convert(sys.argv[1], sys.argv[2])
