"""Build a two-month-ahead forecasting table from the cleaned SLTDA data."""

from calendar import monthrange
from collections import Counter
from math import cos, isfinite, log, pi, sin
from statistics import mean, pstdev

from arrival_data import DATA, load_arrivals, save_csv

HORIZON = 2
HISTORY = 15
OTHER = "Other markets"
OFFSET = 10
FEATURES = [
    "season_sin", "season_cos", "days",
    "log_latest", "log_recent", "log_year_ago", "log_level",
    "recent_yoy", "latest_yoy", "short_change", "recent_vs_level",
    "year_ago_vs_level", "prior_season_step", "volatility", "log_share",
    "national_yoy", "national_short_change", "national_season_step",
]


def shift_month(month, steps):
    """Add or subtract calendar months from a YYYY-MM date."""
    year, number = map(int, month.split("-"))
    if not 1 <= number <= 12:
        raise ValueError(f"Invalid month: {month}")
    extra_years, index = divmod(number - 1 + steps, 12)
    return f"{year + extra_years:04d}-{index + 1:02d}"


def select_markets(data):
    """Freeze membership using the first year's counts only."""
    counts = Counter()
    for month in range(1, 13):
        counts.update(data[f"2022-{month:02d}"])
    ranked = sorted(counts, key=lambda name: (-counts[name], name))
    if len(ranked) < 50 or OTHER in counts:
        raise ValueError("Check the 2022 source market labels.")
    return ranked[:50]


def build_panel(data):
    """Give every month the same 50 named markets and one combined group."""
    names = select_markets(data)
    panel = {}
    for month, counts in sorted(data.items()):
        missing = set(names) - counts.keys()
        if missing:
            raise ValueError(f"Missing named market in {month}: {sorted(missing)}")
        row = {name: counts[name] for name in names}
        row[OTHER] = sum(value for name, value in counts.items() if name not in row)
        if sum(row.values()) != sum(counts.values()):
            raise ValueError(f"Grouping changed the total for {month}")
        panel[month] = row
    return panel


def level(count):
    """The offset makes the log finite for zero arrivals."""
    return log(count + OFFSET)


def change(current, reference):
    return level(current) - level(reference)


def features_for(panel, target):
    """Build inputs without reading arrivals for the target or preceding month."""
    as_of = shift_month(target, -HORIZON)
    history = [shift_month(as_of, -i) for i in range(HISTORY)]
    missing = [date for date in history if date not in panel]
    if missing:
        raise ValueError(f"Missing history for {target}: {missing}")

    year, month = map(int, target.split("-"))
    angle = 2 * pi * (month - 1) / 12
    # Latest observation comes first. Index 0 is t-2 and index 10 is t-12.
    national = [sum(panel[date].values()) for date in history]
    national_recent = mean(national[:3])
    national_previous = mean(national[12:15])
    rows = []
    for market in panel[as_of]:
        x = [panel[date][market] for date in history]
        latest, seasonal = x[0], x[10]
        recent = mean(x[:3])
        previous = mean(x[12:15])
        annual = mean(x[:12])

        row = {
            "target_month": target, "as_of": as_of, "market": market,
            "latest": latest, "seasonal": seasonal,
            "anchor": 0.8 * seasonal + 0.2 * recent,
            "season_sin": sin(angle), "season_cos": cos(angle),
            "days": monthrange(year, month)[1],
            "log_latest": level(latest), "log_recent": level(recent),
            "log_year_ago": level(seasonal), "log_level": level(annual),
            "recent_yoy": change(recent, previous),
            "latest_yoy": change(latest, x[12]),
            "short_change": change(latest, mean(x[1:4])),
            "recent_vs_level": change(recent, annual),
            "year_ago_vs_level": change(seasonal, annual),
            "prior_season_step": change(seasonal, previous),
            "volatility": pstdev(level(value) for value in x[:12]),
            "log_share": change(recent, national_recent),
            "national_yoy": change(national_recent, national_previous),
            "national_short_change": change(national[0], mean(national[1:4])),
            "national_season_step": change(national[10], national_previous),
        }
        if not all(isfinite(row[key]) for key in FEATURES):
            raise ValueError(f"Invalid feature for {market} in {target}.")
        rows.append(row)
    return rows


def build_examples(panel):
    """Attach the observed target separately, after all predictors are ready."""
    months = sorted(panel)
    if not months or months != [shift_month(months[0], i) for i in range(len(months))]:
        raise ValueError("The monthly series must have no gaps.")
    warmup = HORIZON + HISTORY - 1
    examples = []
    for target in months[warmup:]:
        for inputs in features_for(panel, target):
            actual = panel[target][inputs["market"]]
            examples.append({**inputs, "actual": actual})
    return examples


def main():
    panel = build_panel(load_arrivals())
    examples = build_examples(panel)
    panel_rows = [{"month": month, **counts} for month, counts in panel.items()]
    save_csv(DATA / "panel.csv", panel_rows)
    save_csv(DATA / "model_table.csv", examples)

    print(f"Panel: {len(panel)} months x {len(panel_rows[0]) - 1} groups")
    print(f"Target months: {examples[0]['target_month']} to {examples[-1]['target_month']}")
    print(f"Model table: {len(examples):,} rows x {len(examples[0])} columns")
    print(f"Model inputs: {len(FEATURES)}")
    future = shift_month(max(panel), HORIZON)
    india = next(r for r in features_for(panel, future) if r["market"] == "India")
    print(f"India, {future}: data through {india['as_of']}, starting estimate {india['anchor']:,.0f}")
    print("Saved data/processed/panel.csv and data/processed/model_table.csv")


if __name__ == "__main__":
    main()
