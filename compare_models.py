"""Check that all methods used the same observations and compare their errors."""

from collections import Counter
from math import isclose

from build_features import HORIZON, shift_month
from evaluation import FOLD_MONTHS, FOLD_STARTS, column, score


def validate_reports(metrics, predictions, methods):
    """Check dates, duplicate rows and saved scores before ranking any method."""
    if len(metrics) != len(methods) or {r["method"] for r in metrics} != methods:
        raise ValueError("The report does not contain the expected methods.")
    expected = {shift_month(s, i) for s in FOLD_STARTS for i in range(FOLD_MONTHS)}
    if Counter(r["target_month"] for r in predictions) != {m: 51 for m in expected}:
        raise ValueError("Unexpected validation dates or row counts.")

    observations = {}
    for row in predictions:
        month = row["target_month"]
        key = (month, row["market"])
        if key in observations or row["as_of"] != shift_month(month, -HORIZON):
            raise ValueError(f"Duplicate or incorrectly dated observation: {key}")
        observations[key] = float(row["actual"])

    for row in metrics:
        if int(row["n"]) != len(predictions):
            raise ValueError("The reported observation count is incorrect.")
        actual = column(predictions, "actual")
        recalculated = score(actual, column(predictions, row["method"]))
        for metric, value in recalculated.items():
            if not isclose(float(row[metric]), value, abs_tol=1e-7, rel_tol=1e-9):
                raise ValueError(f"Check saved {metric} for {row['method']}.")
    return observations


def compare(baseline, advanced):
    reference = min(baseline, key=lambda r: float(r["MAE"]))
    base_error = float(reference["MAE"])
    if base_error <= 0:
        raise ValueError("Relative MAE reduction needs a positive baseline error.")
    ordered = sorted(baseline + advanced, key=lambda r: (float(r["MAE"]), r["method"]))
    result = []
    for rank, row in enumerate(ordered, 1):
        reduction = 100 * (base_error - float(row["MAE"])) / base_error
        result.append({"rank": rank, **row, "best_baseline": reference["method"],
                       "mae_reduction_pct": round(reduction, 4)})
    return result


def draw_comparison(rows, path):
    """Render the pooled validation results without needing a desktop display."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, teal, orange, muted = "#17353B", "#007568", "#B0511C", "#6B858C"
    baseline = rows[0]["best_baseline"]
    fig, ax = plt.subplots(figsize=(11.6, 6.0))
    fig.subplots_adjust(left=0.225, right=0.97, top=0.78, bottom=0.16)
    fig.text(0.035, 0.91, "Forecast errors by model", fontsize=20, color=ink, weight="bold")
    fig.text(0.035, 0.845, "Mean absolute error in arrivals per market per month. Lower values are better.",
             fontsize=11.5, color=ink)
    values = [float(r["MAE"]) for r in rows]
    colors = [teal if r["rank"] == 1 else orange if r["method"] == baseline else muted
              for r in rows]
    bars = ax.barh(range(len(rows)), values, height=0.53, color=colors)
    ax.set_yticks(range(len(rows)), [r["method"] for r in rows], color=ink, fontsize=11)
    ax.set_ylim(len(rows) - 0.45, -0.55)
    ax.set_xlim(0, max(values) * 1.16)
    ax.set_xticks([])
    ax.bar_label(bars, labels=[f"{v:,.2f}" for v in values], padding=7, fontsize=11, color=ink)
    ax.tick_params(length=0, pad=10)
    ax.spines[:].set_visible(False)
    fig.text(0.035, 0.085, f"Lowest MAE: {rows[0]['method']}", fontsize=10.5, color=teal, weight="bold")
    fig.text(0.45, 0.085, f"Strongest baseline: {baseline}", fontsize=10.5, color=orange, weight="bold")
    fig.text(0.035, 0.032, "SLTDA monthly arrivals  |  Four validation windows, August 2024 to November 2025  |  816 predictions per method",
             fontsize=9.5, color=ink)
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)
