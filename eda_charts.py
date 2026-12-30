"""Four charts for the Serendib exploratory analysis."""

import matplotlib

matplotlib.use("Agg")  # Save PNG files even when no desktop display is available.
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.ticker import StrMethodFormatter

INK, MUTED = "#142F38", "#425F66"
TEAL, RUST, GRID = "#00766B", "#B64422", "#DCE6E5"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def canvas(title, subtitle, height=5.8, left=0.095):
    fig, ax = plt.subplots(figsize=(12, height))
    fig.subplots_adjust(left=left, right=0.965, top=1 - 1.26 / height, bottom=0.84 / height)
    fig.text(0.034, 1 - 0.47 / height, title, fontsize=20, weight="bold", color=INK)
    fig.text(0.035, 1 - 0.86 / height, subtitle, fontsize=11.5, color=MUTED)
    fig.text(0.035, 0.20 / height, "Source: Sri Lanka Tourism Development Authority, Tourist Arrivals from All Countries",
             fontsize=9, color=MUTED)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=8, labelsize=10.5, colors=INK)
    ax.set_axisbelow(True)
    return fig, ax


def save(fig, file):
    fig.savefig(file, dpi=150, facecolor="white")
    plt.close(fig)


def trend_chart(folder, monthly):
    counts = [r["arrivals"] for r in monthly]
    peak = counts.index(max(counts))
    low = counts.index(min(counts))
    fig, ax = canvas("Monthly tourist arrivals in Sri Lanka",
                     "Arrivals by month from January 2022 to November 2026. Each point represents one month.")
    ax.grid(axis="y", color=GRID)
    ax.set_ylim(0, 314000)
    ax.set_xlim(-0.8, len(counts) + 0.4)
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ticks = list(range(0, len(counts), 6))
    ax.set_xticks(ticks, [monthly[i]["month"][:4] if i % 12 == 0 else "Jul" for i in ticks])
    ax.plot(counts, color=TEAL, lw=2.4, marker="o", markersize=3.4)
    ax.fill_between(range(len(counts)), counts, color=TEAL, alpha=0.065)
    for i in (low, peak, len(counts) - 1):
        year, month = monthly[i]["month"].split("-")
        label = f"{MONTHS[int(month)-1]} {year}   {counts[i]:,}"
        ax.scatter(i, counts[i], color=INK, s=34, zorder=3)
        if i == len(counts) - 1:
            label = label.replace("   ", "\n")
        ax.annotate(label, (i, counts[i]), xytext=(0, -21 if i == low else 10),
                    textcoords="offset points", ha="right" if i > peak else "center",
                    fontsize=10, weight="bold", color=INK,
                    bbox=dict(facecolor="white", edgecolor="none", pad=1.2, alpha=0.85))
    save(fig, folder / "trend.png")


def change_chart(folder, monthly, yearly):
    changes = [r["difference"] for r in monthly if r["month"].startswith("2026-")]
    gap = yearly[-1]["jan_nov"] - yearly[-2]["jan_nov"]
    fig, ax = canvas("Monthly change in arrivals from 2025 to 2026",
                     f"Each bar compares the same month in both years. Net change from January to November: {gap:+,} arrivals.")
    ax.set_ylim(-56500, 50500)
    ax.set_xticks(range(len(changes)), MONTHS[:len(changes)])
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.grid(axis="y", color=GRID)
    ax.axhline(0, lw=1, color=INK)
    colors = [TEAL if n >= 0 else RUST for n in changes]
    bars = ax.bar(range(len(changes)), changes, width=0.65, color=colors)
    ax.bar_label(bars, labels=[f"{n:+,}" for n in changes], color=INK, fontsize=10.2, padding=6)
    save(fig, folder / "changes.png")


def season_chart(folder, seasonal):
    keys = ["2022", "2023", "2024", "2025", "mean_index"]
    matrix = [[r[key] for r in seasonal] for key in keys]
    fig, ax = canvas("How busy is each month relative to its year?",
                     "100 is the monthly average for that year. Orange means below average and green means above average.",
                     height=5.7, left=0.11)
    colors = LinearSegmentedColormap.from_list("index", ["#CC592F", "#FFF4E9", "#F0F8F6", "#006259"])
    ax.imshow(matrix, norm=TwoSlopeNorm(vmin=45, vcenter=100, vmax=180), cmap=colors, aspect="auto")
    ax.set_yticks(range(len(keys)), keys[:-1] + ["Mean"])
    ax.set_xticks(range(12), MONTHS)
    ax.xaxis.tick_top()
    ax.set_xticks([i + 0.5 for i in range(11)], minor=True)
    ax.set_yticks([i + 0.5 for i in range(4)], minor=True)
    ax.tick_params(which="minor", length=0)
    ax.grid(which="minor", lw=2, color="white")
    ax.axhline(3.5, color="white", lw=7)
    for i, row in enumerate(matrix):
        for j, value in enumerate(row):
            ax.text(j, i, f"{value:.1f}", ha="center", va="center", fontsize=11,
                    color="white" if value >= 160 else INK, weight="bold" if i == 4 else "normal")
    fig.text(0.965, 0.50 / 5.7, "The mean gives equal weight to each of the four complete years.",
             ha="right", color=MUTED, fontsize=9.5)
    save(fig, folder / "seasonality.png")


def market_chart(folder, markets, total):
    top = markets[:10]
    share = 100 * sum(r["jan_nov_2026"] for r in top) / total
    fig, ax = canvas("Leading source markets for Sri Lanka",
                     f"The ten largest markets accounted for {share:.2f}% of arrivals from January to November 2026.",
                     height=6.85, left=0.195)
    counts = [r["jan_nov_2026"] for r in top]
    ax.barh(range(len(top)), counts, color=[TEAL] + ["#719E9C"] * (len(top)-1), height=0.54)
    ax.set_yticks(range(len(top)), [r["market"] for r in top])
    ax.set_xlim(0, max(counts) * 1.68)
    ax.set_ylim(len(top) - 0.5, -0.5)
    ax.set_xticks([])
    for label, x, align in [("Arrivals", 0, "left"), ("Share", 0.81, "right"), ("vs 2025", 0.993, "right")]:
        ax.text(x, 1.012, label, transform=ax.transAxes, ha=align, fontsize=10, color=MUTED, weight="bold")
    for i, row in enumerate(top):
        ax.text(counts[i] + 10000, i, f"{counts[i]:,}", va="center", color=INK, fontsize=10.8)
        change = row["change_pct"]
        ax.text(0.81, i, f"{row['share_pct']:.2f}%", transform=ax.get_yaxis_transform(),
                ha="right", va="center", fontsize=10.8, color=INK)
        label = f"{change:+.2f}%" if change is not None else "n/a"
        ax.text(0.993, i, label, transform=ax.get_yaxis_transform(), ha="right", va="center",
                fontsize=10.8, color=RUST if change is not None and change < 0 else TEAL)
    fig.text(0.965, 0.49 / 6.85, "Change compares January to November in both years.",
             ha="right", color=MUTED, fontsize=9.5)
    save(fig, folder / "markets.png")


def draw_charts(folder, monthly, yearly, seasonal, markets):
    trend_chart(folder, monthly)
    change_chart(folder, monthly, yearly)
    season_chart(folder, seasonal)
    market_chart(folder, markets, yearly[-1]["jan_nov"])
