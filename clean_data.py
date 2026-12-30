"""Turn the SLTDA worksheets into one record per market and month."""

import csv
from collections import Counter

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from inspect_sources import DATA, MONTHS, get_workbook

OUTPUT = DATA / "processed"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def save_csv(path, rows, fields):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def market_name(label, aliases):
    # Collapse repeated spaces and line breaks before looking up spelling variants.
    name = " ".join(label.split())
    return aliases.get(name, name)


def check_blank(row, column, country_total, month_total):
    """A single blank may be zero only if both independent totals imply zero."""
    if row.count(None) != 1 or column.count(None) != 1:
        raise ValueError("Multiple blanks in a row or column need manual review.")
    row_sum = sum(value for value in row if value is not None)
    column_sum = sum(value for value in column if value is not None)
    if country_total != row_sum or month_total != column_sum:
        raise ValueError("The two totals do not both support a zero. Review the source.")
    return row_sum, column_sum


def read_sheet(sheet, months):
    # The heading changes position across workbooks. Keep Excel's row numbers.
    rows = enumerate(sheet.values, start=1)
    header = next((r for _, r in rows if "Country" in r), None)
    if header is None:
        raise ValueError("Country heading not found.")
    country = header.index("Country")
    start = country + 1
    stop = start + months
    labels = [str(v).strip()[:3] for v in header[start:stop]]
    if labels != MONTHS[:months] or not str(header[stop]).startswith("Total"):
        raise ValueError("Unexpected month headings.")

    entries = []
    for number, row in rows:
        rank = row[country - 1]
        if rank == "Total":
            published = row[start:stop]
            if not entries or sum(published) != row[stop]:
                raise ValueError("Check the national total row.")
            return entries, published, start
        if row[country] in (None, "Country") and not isinstance(rank, int):
            continue  # Page titles and repeated column headings.
        if rank != len(entries) + 1 or not str(row[country] or "").strip():
            raise ValueError(f"Unexpected country row {number}.")
        counts = row[start:stop]
        for value in counts:
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError(f"Invalid count in row {number}.")
        entries.append((number, row[country].strip(), counts, row[stop]))
    raise ValueError("National total row not found.")


def clean_year(path, year, months, aliases):
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = book.worksheets[0]
        title = sheet.title
        entries, published, start = read_sheet(sheet, months)
    finally:
        book.close()

    records, decisions, monthly = [], [], []
    seen = set()
    for number, source, values, total in entries:
        market = market_name(source, aliases)
        if market in seen:
            raise ValueError(f"Duplicate market in {year} after name cleanup: {market}")
        seen.add(market)
        row_sum = 0
        for index, value in enumerate(values):
            month = f"{year}-{index + 1:02d}"
            inferred = value is None
            if inferred:
                column = [row[2][index] for row in entries]
                known_row, known_column = check_blank(values, column, total, published[index])
                cell = get_column_letter(start + index + 1) + str(number)
                value = 0
                decisions.append(dict(month=month, market=market, workbook=path.name,
                                      cell=cell, known_row_sum=known_row, row_total=total,
                                      known_month_sum=known_column, month_total=published[index],
                                      filled_value=value))
            row_sum += value
            records.append(dict(month=month, source_label=source, market=market,
                                arrivals=value, workbook=path.name, sheet=title,
                                excel_row=number, inferred_zero=int(inferred)))
        if row_sum != total:
            raise ValueError(f"Country total mismatch for {source} in {year}.")

    # Recalculate national totals from the actual output records.
    sums = Counter()
    for record in records:
        sums[record["month"]] += record["arrivals"]
    for index, expected in enumerate(published, 1):
        month = f"{year}-{index:02d}"
        actual = sums[month]
        if actual != expected:
            raise ValueError(f"National total mismatch for {month}.")
        monthly.append(dict(month=month, published=expected, calculated=actual,
                            difference=actual - expected))
    return records, decisions, monthly


def main():
    sources = read_csv(DATA / "sources.csv")
    periods = [(int(item["year"]), int(item["months"])) for item in sources]
    if periods != [(2022, 12), (2023, 12), (2024, 12), (2025, 12), (2026, 11)]:
        raise ValueError("Expected January 2022 through November 2026.")
    names = read_csv(DATA / "market_aliases.csv")
    aliases = {row["source_name"]: row["market"] for row in names}
    if len(aliases) != len(names) or not all(aliases.values()):
        raise ValueError("Check the name mapping for duplicate or empty entries.")

    records, decisions, monthly = [], [], []
    for item, (year, months) in zip(sources, periods):
        path = get_workbook(item)  # Reuse the verified files from Step 2.
        cleaned, gaps, checks = clean_year(path, year, months, aliases)
        records.extend(cleaned)
        decisions.extend(gaps)
        monthly.extend(checks)

    records.sort(key=lambda row: (row["month"], row["market"]))
    # Write only after all five workbooks pass the checks.
    OUTPUT.mkdir(parents=True, exist_ok=True)
    save_csv(OUTPUT / "country_month.csv", records, records[0].keys())
    save_csv(OUTPUT / "monthly_audit.csv", monthly, monthly[0].keys())
    save_csv(OUTPUT / "missing_audit.csv", decisions,
             ["month", "market", "workbook", "cell", "known_row_sum", "row_total",
              "known_month_sum", "month_total", "filled_value"])

    print(f"Cleaned rows: {len(records):,}")
    print(f"Unique market labels: {len({r['market'] for r in records})}")
    print(f"Verified zero fills: {len(decisions)}")
    for row in decisions:
        print(f"  {row['market']} | {row['month']} | {row['workbook']} {row['cell']}")
    print(f"Monthly totals matched: {len(monthly)}/{len(monthly)}")
    print("Saved three CSV files in data/processed/")


if __name__ == "__main__":
    main()
