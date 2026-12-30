"""Inspect the SLTDA 2022 arrivals workbook without changing it."""

from pathlib import Path

from openpyxl import load_workbook

SOURCE = Path(__file__).parent / "data" / "raw" / "2022.xlsx"


def inspect_sheet(sheet):
    # B holds the row number, C the country, D to O the months, and P the total.
    rows = sheet.iter_rows(min_row=3, min_col=2, max_col=16, values_only=True)
    header = next(rows)
    if header[1] != "Country" or header[-1] != "Total":
        raise ValueError("Unexpected headings. Use the 2022 all-countries workbook.")

    months = [name.strip() for name in header[2:-1]]
    country_totals = {}
    blanks = []
    national_total = None

    for number, country, *counts, annual in rows:
        if number == "Total":
            national_total = annual
            break
        # Section headings repeat in the middle of the spreadsheet.
        if not isinstance(number, int):
            continue
        if country in country_totals:
            raise ValueError(f"Duplicate country label: {country}")
        country_totals[country] = annual
        for month, value in zip(months, counts):
            if value is None:
                blanks.append((country, month))

    if not country_totals or national_total is None:
        raise ValueError("Missing country rows or national total.")

    # Use the published annual figures. A blank monthly cell remains unresolved.
    calculated = sum(country_totals.values())
    print(f"Country rows: {len(country_totals)}")
    print(f"Sum of country totals: {calculated:,}")
    print(f"National total: {national_total:,}")
    print(f"Blank monthly cells: {len(blanks)}")
    for country, month in blanks:
        print(f"  {country}, {month} 2022")
    if calculated != national_total:
        raise ValueError("Country totals do not match the national total.")


if __name__ == "__main__":
    if not SOURCE.is_file():
        raise SystemExit("Save the SLTDA file as data/raw/2022.xlsx. See README.md.")
    book = load_workbook(SOURCE, read_only=True, data_only=True)
    try:
        inspect_sheet(book.worksheets[0])
    finally:
        book.close()
