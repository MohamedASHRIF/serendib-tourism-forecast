"""Summarise errors at market and national level for the 2026 test period."""

from calendar import month_abbr
from collections import defaultdict
from math import fsum

import numpy as np

from evaluation import SEED, column, feature_frame, score, to_counts

SEASONAL = "Same month last year"


def national_totals(predictions, methods):
    months = defaultdict(list)
    for row in predictions:
        months[row["target_month"]].append(row)

    result = []
    for month, rows in sorted(months.items()):
        if len(rows) != 51 or len({r["market"] for r in rows}) != 51:
            raise ValueError(f"Expected 51 distinct markets in {month}.")
        totals = {name: fsum(float(r[name]) for r in rows) for name in methods}
        result.append(dict(target_month=month, as_of=rows[0]["as_of"],
                           actual=sum(int(r["actual"]) for r in rows), **totals))
    return result


def market_errors(predictions, selected):
    groups = defaultdict(list)
    for row in predictions:
        groups[row["market"]].append(row)

    report = []
    for name, rows in groups.items():
        actual = column(rows, "actual")
        predicted = column(rows, selected)
        errors = predicted - actual
        worst = int(np.argmax(abs(errors)))
        seasonal_mae = abs(column(rows, SEASONAL) - actual).mean()
        report.append(dict(market=name, method=selected, months=len(rows), actual=int(actual.sum()),
                           **score(actual, predicted), seasonal_MAE=seasonal_mae,
                           worst_month=rows[worst]["target_month"], worst_error=errors[worst]))
    return sorted(report, key=lambda r: -r["MAE"])


def grouped_importance(bundle, rows, repeats=25):
    """Measure sensitivity after selection. Shuffle related predictors together."""
    groups = {
        "Calendar": ["season_sin", "season_cos", "days"],
        "Market size": ["log_latest", "log_recent", "log_year_ago", "log_level", "log_share"],
        "Market growth": ["recent_yoy", "latest_yoy", "short_change", "recent_vs_level"],
        "Seasonal pattern": ["year_ago_vs_level", "prior_season_step"],
        "Volatility": ["volatility"],
        "National trend": ["national_yoy", "national_short_change", "national_season_step"],
    }
    x = feature_frame(rows)
    y = column(rows, "actual")
    rng = np.random.default_rng(SEED)

    def mae(frame):
        z = bundle["model"].predict(frame)
        return abs(to_counts(rows, z, bundle["weight"]) - y).mean()

    original = mae(x)
    result = []
    for name, keys in groups.items():
        changes = []
        for _ in range(repeats):
            perturbed = x.copy()
            order = rng.permutation(len(x))
            perturbed[keys] = x[keys].to_numpy()[order]
            changes.append(mae(perturbed) - original)
        result.append(dict(group=name, predictors=" ".join(keys), repeats=repeats,
                           original_MAE=original, mean_MAE_change=np.mean(changes),
                           std_MAE_change=np.std(changes)))
    return sorted(result, key=lambda r: -r["mean_MAE_change"])


def draw_chart(national, selected, path):
    """Compare national totals and show the sign of the selected model's error."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    ink, teal, rust, grey = "#17353B", "#007568", "#B0511C", "#637E86"
    actual = column(national, "actual")
    predicted = column(national, selected)
    errors = predicted - actual
    months = [month_abbr[int(r["target_month"][-2:])] for r in national]
    positions = np.arange(len(months))
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(11.6, 7.3), sharex=True,
                                     gridspec_kw={"height_ratios": [2.4, 1]})
    fig.subplots_adjust(left=0.095, right=0.965, top=0.775, bottom=0.13, hspace=0.36)
    fig.text(0.045, 0.922, "Sri Lanka tourist arrivals", color=ink, weight="bold", fontsize=21)
    fig.text(0.045, 0.87, "National totals from 51 market groups, January to November 2026",
             fontsize=12, color=ink)
    top.plot(positions, actual, "-o", color=ink, lw=2.8, label="Recorded arrivals")
    top.plot(positions, predicted, "-s", color=teal, lw=2.3, ms=5, label=selected)
    top.plot(positions, column(national, SEASONAL), "--", lw=1.8, color=grey, label=SEASONAL)
    top.legend(loc="lower left", bbox_to_anchor=(0, 1.01), frameon=False, ncol=3,
               fontsize=10.5, borderaxespad=0, labelcolor=ink)
    bottom.set_title(f"{selected} forecast minus recorded arrivals", color=ink, loc="left",
                     fontsize=11, weight="bold", pad=11)
    bars = bottom.bar(positions, errors, width=0.55, color=[rust if e > 0 else teal for e in errors])
    bottom.axhline(0, color=ink, lw=0.8)
    bottom.margins(y=0.24)
    bottom.bar_label(bars, labels=[f"{e:+,.0f}" for e in errors], padding=4, fontsize=9, color=ink)
    bottom.set_xticks(positions, months, fontsize=11)
    for ax in (top, bottom):
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=8, colors=ink)
        ax.grid(axis="y", color="#DFE8E8")
        ax.set_axisbelow(True)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:,.0f}"))
    fig.text(0.045, 0.034, "Source  SLTDA monthly arrivals    |    Two-month forecasts    |    "
             "Model fitted through November 2025", color=ink, fontsize=9.5)
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)
