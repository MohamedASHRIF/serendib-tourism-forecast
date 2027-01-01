"""Bridge the saved Extra Trees model and the local dashboard."""

from collections import defaultdict
import json
from math import isclose

from arrival_data import DATA, RESULTS, load_arrivals, read_table
from build_features import build_panel, shift_month
from forecast_model import forecast_in_panel_order, load_model

FINAL = RESULTS / "final"


def scenario(bundle, panel, market=-1, shift=0):
    """Adjust a copy of the last month, then recompute all 51 forecasts."""
    month = max(panel)
    latest = panel[month].copy()
    if type(market) is not int or not -1 <= market < len(latest):
        raise ValueError("Choose all markets (-1) or a valid market index.")
    if type(shift) is not int or not -30 <= shift <= 30:
        raise ValueError("Enter a whole percentage between -30 and 30.")

    for index, name in enumerate(latest):
        if market == -1 or market == index:
            # Round nonnegative half counts up, including when all markets change.
            latest[name] = (latest[name] * (100 + shift) + 50) // 100
    estimates = forecast_in_panel_order(bundle, {**panel, month: latest})
    return {"latest": list(latest.values()), "forecast": estimates}


def historical_test(markets, panel, methods, start, end):
    """Index the original test predictions by month and source market."""
    data = defaultdict(dict)
    for row in read_table(FINAL / "test_predictions.csv"):
        month, name = row["target_month"], row["market"]
        if (name in data[month] or month not in panel or name not in panel[month]
                or int(row["actual"]) != panel[month][name]):
            raise ValueError("Test observations do not match the arrivals panel.")
        data[month][name] = row

    months = [m for m in panel if start <= m <= end]
    if sorted(data) != months or any(set(data[m]) != set(markets) for m in months):
        raise ValueError("Test coverage is incomplete.")
    estimates = {
        method: [[float(data[m][name][method]) for name in markets] for m in months]
        for method in methods
    }
    return {"months": months, "estimates": estimates}


def dashboard_data(bundle, panel):
    """Refuse a stale model or report instead of mixing different experiments."""
    summary = json.loads((FINAL / "summary.json").read_text(encoding="utf-8"))
    selection = summary["selection"]
    months = sorted(panel)
    markets = list(panel[months[-1]])
    if (bundle["method"] != selection["method"] or bundle["settings"] != selection["settings"]
            or bundle["weight"] != selection["weight"]
            or bundle["training_rows"] != summary["deployment_rows"]
            or bundle["trained_through"] != summary["deployment_end"]
            or months[-1] != summary["deployment_end"]
            or shift_month(months[-1], bundle["horizon"]) != summary["forecast_month"]):
        raise ValueError("The deployment model and evaluation summary differ.")

    baseline = scenario(bundle, panel)
    saved = read_table(FINAL / "forecast.csv")
    expected = {r["market"]: float(r["forecast"]) for r in saved}
    if (len(saved) != len(markets) or set(expected) != set(markets)
            or not all(isclose(expected[m], value, abs_tol=1e-6)
                       for m, value in zip(markets, baseline["forecast"], strict=True))):
        raise ValueError("Fresh model predictions differ from the saved forecast.")

    metrics = read_table(FINAL / "metrics.csv")
    choices = read_table(FINAL / "selection.csv")
    validation = {r["method"]: float(r["validation_MAE"]) for r in choices}
    methods = [r["method"] for r in metrics]
    if (len(methods) != 8 or len(validation) != 8 or set(methods) != set(validation)
            or any(int(row["n"]) != summary["test_rows"] for row in metrics)):
        raise ValueError("The method comparison is incomplete.")
    for r in metrics:
        r["validation_MAE"] = validation[r["method"]]

    return {
        "markets": markets, "months": months,
        "observed": [[panel[m][name] for name in markets] for m in months],
        "baseline": baseline, "summary": summary, "metrics": metrics,
        "test": historical_test(markets, panel, methods, summary["test_start"], summary["test_end"]),
        "importance": read_table(FINAL / "importance.csv"),
    }


def load_dashboard():
    """Load the local model and verify that market IDs match the processed CSV."""
    bundle = load_model()
    panel = build_panel(load_arrivals())
    saved = read_table(DATA / "panel.csv")
    if (len(saved) != len(panel) or [r["month"] for r in saved] != sorted(panel)
            or list(saved[0])[1:] != list(panel[max(panel)])
            or any(int(r[k]) != n for r in saved for k, n in panel[r["month"]].items())):
        raise ValueError("Rebuild the processed panel before launching the app.")
    return bundle, panel, dashboard_data(bundle, panel)
