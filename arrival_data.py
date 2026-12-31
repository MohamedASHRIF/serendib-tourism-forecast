"""Shared CSV functions for exploration and forecasting."""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
MODELS = ROOT / "models"


def read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def save_csv(path, rows):
    if not rows:
        raise ValueError(f"No rows to save in {path.name}.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def load_arrivals():
    """Return monthly market counts after checking them against SLTDA totals."""
    data = {}
    for row in read_table(DATA / "country_month.csv"):
        date, market = row["month"], row["market"]
        counts = data.setdefault(date, {})
        value = int(row["arrivals"])
        if not market.strip() or market in counts or value < 0:
            raise ValueError(f"Duplicate or invalid count for {market}, {date}")
        counts[market] = value

    audit = read_table(DATA / "monthly_audit.csv")
    published = {r["month"]: int(r["published"]) for r in audit}
    expected = {f"{y}-{m:02d}" for y in range(2022, 2027) for m in range(1, 13)}
    expected.remove("2026-12")
    if set(data) != expected or set(published) != expected or len(audit) != len(expected):
        raise ValueError("Expected January 2022 through November 2026 exactly once in the audit.")
    for date, counts in data.items():
        if sum(counts.values()) != published[date]:
            raise ValueError(f"Total mismatch for {date}. Check the cleaning output.")
    return data
