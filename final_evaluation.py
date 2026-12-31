"""Freeze validation choices, measure 2026 errors and refit for January 2027."""

import json
from math import fsum, isclose, isfinite

from arrival_data import DATA, RESULTS, load_arrivals, read_table, save_csv
from build_features import HORIZON, build_panel, shift_month
from compare_models import validate_reports
from error_analysis import (SEASONAL, draw_chart, grouped_importance, market_errors,
                            national_totals)
from evaluation import (CUTOFF, FOLD_MONTHS, FOLD_STARTS, TEST_START, WEIGHTS,
                        column, development_rows, score)
from forecast_model import fit_model, forecast, load_model, predict_counts, save_model
from train_advanced import ADVANCED_NAMES, BASELINES, REFERENCE_NAMES, advanced_models
from train_baselines import RULES, baseline_models

ADVANCED = RESULTS / "advanced"
OUTPUT = RESULTS / "final"
TEST_END = "2026-11"


def select_settings(registry):
    """Use only the earlier cross-validation reports to select each setting."""
    grid = read_table(BASELINES / "candidates.csv") + read_table(ADVANCED / "candidates.csv")
    expected = {(m, s, w) for m, s in registry for w in WEIGHTS}
    expected.update((m, "rule", 0.0) for m in RULES)
    keys = {(r["method"], r["settings"], float(r["weight"])) for r in grid}
    if len(grid) != len(expected) or keys != expected:
        raise ValueError("Missing, duplicate or unexpected validation settings.")

    n = len(FOLD_STARTS) * FOLD_MONTHS * 51
    for r in grid:
        if int(r["n"]) != n or not isfinite(float(r["MAE"])) or float(r["MAE"]) < 0:
            raise ValueError("Invalid validation score or observation count.")

    best = {}
    for r in sorted(grid, key=lambda r: (float(r["MAE"]), r["method"], r["settings"],
                                        float(r["weight"]))):
        best.setdefault(r["method"], r)

    # Verify the winners against their original predictions and Step 7 ranking.
    def check(folder, names):
        return validate_reports([best[m] for m in names],
                                read_table(folder / "predictions.csv"), names)

    if check(BASELINES, REFERENCE_NAMES) != check(ADVANCED, ADVANCED_NAMES):
        raise ValueError("The validation reports cover different observations.")
    ranked = read_table(ADVANCED / "comparison.csv")
    if [r["method"] for r in ranked] != list(best):
        raise ValueError("Rebuild the validation ranking before final evaluation.")

    # Select the strongest advanced model. Keep all reference methods in the comparison.
    selected = next(m for m in best if m in ADVANCED_NAMES)
    choices = []
    for position, r in enumerate(ranked, 1):
        candidate = best[r["method"]]
        if (r["settings"] != candidate["settings"] or float(r["weight"]) != float(candidate["weight"])
                or not isclose(float(r["MAE"]), float(candidate["MAE"]))):
            raise ValueError("The saved ranking and validation settings disagree.")
        choices.append(dict(validation_rank=position, method=r["method"], settings=r["settings"],
                            weight=float(r["weight"]), validation_n=n,
                            validation_MAE=float(r["MAE"]), selected=r["method"] == selected))
    return choices


def holdout_rows(table, panel):
    """Keep December 2025 out of both the evaluation fit and its test targets."""
    rows = [r for r in table if r["target_month"] >= TEST_START]
    months = [shift_month(TEST_START, i) for i in range(11)]
    if months[-1] != TEST_END or max(panel) != TEST_END:
        raise ValueError("Check the end of the 2026 data snapshot.")
    expected = {(month, market) for month in months for market in panel[month]}
    if len(rows) != len(expected) or {(r["target_month"], r["market"]) for r in rows} != expected:
        raise ValueError("Incomplete or duplicate test market-months.")
    for r in rows:
        month = r["target_month"]
        if (r["as_of"] != shift_month(month, -HORIZON)
                or int(r["actual"]) != panel[month][r["market"]]):
            raise ValueError(f"Wrong date or actual value for {month}, {r['market']}.")
    return rows


def evaluate_methods(choices, registry, train, test):
    """Fit each chosen learner once. As time advances only its inputs change."""
    predictions = [{k: r[k] for k in ("target_month", "as_of", "market", "actual")} for r in test]
    selected_model = None
    for spec in choices:
        method = spec["method"]
        if method in RULES:
            estimates = column(test, RULES[method])
        else:
            model = fit_model(spec, registry[method, spec["settings"]], train)
            estimates = predict_counts(model, test)
            if spec["selected"]:
                selected_model = model
        for r, estimate in zip(predictions, estimates, strict=True):
            r[method] = float(estimate)
    if selected_model is None:
        raise ValueError("No selection found among the fitted models.")
    return predictions, selected_model


def metrics(predictions, methods):
    actual = column(predictions, "actual")
    rows = [dict(method=name, n=len(predictions), **score(actual, column(predictions, name)))
            for name in methods]
    return sorted(rows, key=lambda row: row["MAE"])


def main():
    registry = {(m, s): e for m, s, e in baseline_models() + advanced_models()}
    choices = select_settings(registry)
    save_csv(OUTPUT / "selection.csv", choices)
    winner = next(r for r in choices if r["selected"])
    name = winner["method"]
    print(f"Selected on validation: {name} | {winner['settings']} | weight {winner['weight']}",
          flush=True)

    panel = build_panel(load_arrivals())
    table = read_table(DATA / "model_table.csv")
    # Check the full labelled series, including December 2025 for the later refit.
    expected = [(month, market) for month in sorted(panel) if month >= "2023-05"
                for market in panel[month]]
    if [(r["target_month"], r["market"]) for r in table] != expected:
        raise ValueError("Incomplete or reordered model table. Run python build_features.py.")
    train = development_rows(table)
    test = holdout_rows(table, panel)
    methods = [r["method"] for r in choices]
    predictions, fitted = evaluate_methods(choices, registry, train, test)
    save_model(fitted, "evaluation")
    scores = metrics(predictions, methods)
    national = national_totals(predictions, methods)
    save_csv(OUTPUT / "test_predictions.csv", predictions)
    save_csv(OUTPUT / "metrics.csv", scores)
    save_csv(OUTPUT / "national_test.csv", national)
    save_csv(OUTPUT / "national_metrics.csv", metrics(national, methods))
    save_csv(OUTPUT / "by_market.csv", market_errors(predictions, name))
    save_csv(OUTPUT / "importance.csv", grouped_importance(fitted, test))
    draw_chart(national, name, OUTPUT / "actual_vs_predicted.png")

    print(f"Test: {TEST_START} to {TEST_END} | {len(train):,} training rows | {len(test)} test rows")
    print(f"{'Method':<23} {'MAE':>9} {'RMSE':>10} {'WAPE':>9} {'R2':>9}")
    for r in scores:
        print(f"{r['method']:<23} {r['MAE']:>9.2f} {r['RMSE']:>10.2f} "
              f"{r['WAPE']:>8.2f}% {r['R2']:>9.4f}")
    errors = {r["method"]: r["MAE"] for r in scores}
    reduction = 100 * (1 - errors[name] / errors[SEASONAL])
    print(f"{name} market MAE reduction vs same month last year: {reduction:.2f}%")

    # Only now may the deployment fit learn from December 2025 and the test months.
    deployment = fit_model(winner, registry[name, winner["settings"]], table)
    save_model(deployment, "deployment")
    future = forecast(load_model(), panel)
    save_csv(OUTPUT / "forecast.csv", future)
    total = fsum(r["forecast"] for r in future)
    previous = sum(r["same_month_last_year"] for r in future)
    summary = dict(selection=winner, training_end=CUTOFF, training_rows=len(train),
                   test_start=TEST_START, test_end=TEST_END, test_rows=len(test),
                   lowest_test_MAE_method=scores[0]["method"], MAE_reduction_pct=reduction,
                   deployment_end=deployment["trained_through"], deployment_rows=len(table),
                   forecast_month=future[0]["target_month"], national_forecast=total,
                   same_month_last_year=previous, change_pct=100 * (total / previous - 1))
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Refitted {name} on {len(table):,} rows through {deployment['trained_through']}.")
    print(f"{summary['forecast_month']} national forecast: {total:,.0f} arrivals")
    print("Saved results/final/, models/evaluation.pkl and models/deployment.pkl")


if __name__ == "__main__":
    main()
