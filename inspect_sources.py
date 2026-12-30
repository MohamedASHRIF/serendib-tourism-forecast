"""Collect and inspect the five SLTDA tourist arrival workbooks."""

import csv
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

from openpyxl import load_workbook

DATA = Path(__file__).resolve().parent / "data"
RAW = DATA / "raw"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def get_workbook(source):
    """Use an existing original or fetch a missing file from SLTDA."""
    path = RAW / (source["year"] + ".xlsx")
    if path.exists():
        content = path.read_bytes()
    else:
        print("Downloading", path.name)
        with urlopen(source["url"], timeout=45) as response:
            content = response.read()

    # A different file may be an edited copy or a revised release.
    if sha256(content).hexdigest() != source["sha256"]:
        raise ValueError(f"{path.name} differs from the listed source. See data/README.md.")
    if not path.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as file:
            file.write(content)
    return path


def inspect(sheet, year, months):
    rows = iter(sheet.values)
    # The Country column moves between workbooks. Locate it by its heading.
    header = next(row for row in rows if "Country" in row)
    country_col = header.index("Country")
    start = country_col + 1
    end = start + months
    labels = [str(cell).strip()[:3] for cell in header[start:end]]
    if labels != MONTHS[:months] or not str(header[end]).startswith("Total"):
        raise ValueError(f"Unexpected month columns in {year}")

    countries = set()
    monthly_sums = [0] * months
    blanks = []
    for row in rows:
        rank = row[country_col - 1]
        if rank == "Total":
            published = list(row[start:end])
            total = row[end]
            break
        if not isinstance(rank, int):  # Skip page titles and repeated headers.
            continue

        country = row[country_col].strip()
        if country in countries:
            raise ValueError(f"Duplicate country in {year}: {country}")
        countries.add(country)
        for index, count in enumerate(row[start:end]):
            if count is None:
                blanks.append((country, labels[index]))
            elif isinstance(count, int) and count >= 0:
                monthly_sums[index] += count
            else:
                raise ValueError(f"Invalid count for {country}, {labels[index]} {year}")
    else:
        raise ValueError(f"National total row missing for {year}")

    # Compare only observed values. No missing cells are filled in this step.
    if monthly_sums != published or sum(published) != total:
        raise ValueError(f"Published totals do not reconcile for {year}")

    print(f"{year} | {months} months | {len(countries)} countries | {total:,} arrivals")
    for country, month in blanks:
        print(f"  Blank: {country}, {month} {year}")
    return {
        "year": year,
        "months": months,
        "country_rows": len(countries),
        "country_month_cells": len(countries) * months,
        "blank_cells": len(blanks),
        "arrivals": total,
    }


def main():
    with (DATA / "sources.csv").open(encoding="utf-8", newline="") as file:
        sources = list(csv.DictReader(file))
    if [int(item["year"]) for item in sources] != list(range(2022, 2027)):
        raise ValueError("Expected one workbook per year from 2022 through 2026.")

    summary = []
    for source in sources:
        path = get_workbook(source)
        book = load_workbook(path, read_only=True, data_only=True)
        try:
            result = inspect(book.worksheets[0], source["year"], int(source["months"]))
            summary.append(result)
        finally:
            book.close()

    # Write the summary only after all five workbooks pass.
    with (DATA / "source_summary.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=summary[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(summary)

    months = sum(item["months"] for item in summary)
    cells = sum(item["country_month_cells"] for item in summary)
    blanks = sum(item["blank_cells"] for item in summary)
    print(f"Checked {months} monthly totals: {cells:,} country-month cells, {blanks} blanks.")
    print("Saved data/source_summary.csv")


if __name__ == "__main__":
    main()
