"""Summarise Sri Lanka's monthly arrivals from the cleaned SLTDA snapshot."""

import csv
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "processed"
OUTPUT = ROOT / "analysis"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
YEARS = range(2022, 2027)
FULL_YEARS = range(2022, 2026)


def read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def save_table(name, rows):
    with (OUTPUT / name).open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def load_arrivals():
    """Keep one dictionary of market counts for each reporting month."""
    data = {}
    for row in read_table(DATA / "country_month.csv"):
        date, market = row["month"], row["market"]
        counts = data.setdefault(date, {})
        value = int(row["arrivals"])
        if market in counts or value < 0:
            raise ValueError(f"Duplicate or invalid count for {market}, {date}")
        counts[market] = value

    published = {r["month"]: int(r["published"]) for r in read_table(DATA / "monthly_audit.csv")}
    expected = {f"{y}-{m:02d}" for y in YEARS for m in range(1, 13)} - {"2026-12"}
    if set(data) != expected or set(published) != expected:
        raise ValueError("Expected all months from January 2022 to November 2026.")
    for date, counts in data.items():
        if sum(counts.values()) != published[date]:
            raise ValueError(f"Total mismatch for {date}. Check the cleaning output.")
    return data


def percent_change(current, previous):
    if previous is None or previous == 0:
        return None  # No meaningful percentage for an absent or zero baseline.
    return round(100 * (current - previous) / previous, 2)


def national_tables(data):
    totals = {date: sum(values.values()) for date, values in data.items()}
    monthly = []
    for date, count in sorted(totals.items()):
        year, month = date.split("-")
        previous = totals.get(f"{int(year) - 1}-{month}")
        monthly.append(dict(month=date, arrivals=count, prior_year=previous,
                            difference=count - previous if previous is not None else None,
                            change_pct=percent_change(count, previous)))

    # Compare only the eleven months covered in every year.
    yearly = []
    previous = None
    for year in YEARS:
        common = sum(totals[f"{year}-{m:02d}"] for m in range(1, 12))
        december = totals.get(f"{year}-12")
        yearly.append(dict(year=year, jan_nov=common,
                           jan_nov_change_pct=percent_change(common, previous),
                           full_year=common + december if december is not None else None))
        previous = common
    return monthly, yearly


def seasonality(monthly):
    """Give each complete year equal weight by setting its monthly mean to 100."""
    values = {row["month"]: row["arrivals"] for row in monthly}
    averages = {y: mean(values[f"{y}-{m:02d}"] for m in range(1, 13)) for y in FULL_YEARS}
    result = []
    for m, label in enumerate(MONTHS, 1):
        indices = {str(y): 100 * values[f"{y}-{m:02d}"] / averages[y] for y in FULL_YEARS}
        row = {"month": label}
        row.update({year: round(index, 2) for year, index in indices.items()})
        row["mean_index"] = round(mean(indices.values()), 2)
        result.append(row)
    return result


def market_table(data):
    # Only compare a market if all eleven monthly observations are present.
    current = [data[f"2026-{m:02d}"] for m in range(1, 12)]
    prior = [data[f"2025-{m:02d}"] for m in range(1, 12)]
    markets = set.union(*(set(month) for month in current))
    national_total = sum(sum(month.values()) for month in current)
    rows = []
    for market in markets:
        if any(market not in month for month in current):
            raise ValueError(f"Incomplete January-November 2026 coverage for {market}")
        count = sum(month[market] for month in current)
        previous = None
        if all(market in month for month in prior):
            previous = sum(month[market] for month in prior)
        rows.append(dict(market=market, jan_nov_2026=count,
                         share_pct=round(100 * count / national_total, 2),
                         jan_nov_2025=previous, change_pct=percent_change(count, previous)))
    return sorted(rows, key=lambda row: (-row["jan_nov_2026"], row["market"]))


def main():
    from eda_charts import draw_charts

    data = load_arrivals()
    monthly, yearly = national_tables(data)
    seasonal = seasonality(monthly)
    markets = market_table(data)
    OUTPUT.mkdir(exist_ok=True)
    save_table("monthly.csv", monthly)
    save_table("yearly.csv", yearly)
    save_table("seasonality.csv", seasonal)
    save_table("markets.csv", markets)
    draw_charts(OUTPUT, monthly, yearly, seasonal, markets)

    for row in yearly[-2:]:
        print(f"Jan-Nov {row['year']}: {row['jan_nov']:,} arrivals")
    print(f"Year-on-year change: {yearly[-1]['jan_nov_change_pct']:+.2f}%")
    top = markets[0]
    print(f"Largest market: {top['market']} ({top['jan_nov_2026']:,} arrivals, {top['share_pct']:.2f}%)")
    print("Saved 4 charts and 4 CSV tables in analysis/")


if __name__ == "__main__":
    main()
