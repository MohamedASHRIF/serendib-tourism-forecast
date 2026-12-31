"""Run final_evaluation.py locally before running this suite."""

from collections import Counter
import json
import unittest

import numpy as np

from arrival_data import DATA, load_arrivals, read_table
from build_features import FEATURES, HORIZON, build_panel, shift_month
from evaluation import CUTOFF, column, feature_frame
from final_evaluation import ADVANCED, BASELINES, OUTPUT, holdout_rows
from forecast_model import forecast, load_model, predict_counts
from train_advanced import ADVANCED_NAMES, REFERENCE_NAMES


class FinalEvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = build_panel(load_arrivals())
        cls.table = read_table(DATA / "model_table.csv")
        cls.test = holdout_rows(cls.table, cls.panel)
        cls.choices = read_table(OUTPUT / "selection.csv")
        cls.predictions = read_table(OUTPUT / "test_predictions.csv")
        cls.scores = read_table(OUTPUT / "metrics.csv")
        cls.summary = json.loads((OUTPUT / "summary.json").read_text(encoding="utf-8"))
        cls.evaluation = load_model("evaluation")
        cls.deployment = load_model()
        cls.selected = cls.evaluation["method"]

    def test_selection_uses_validation_minima(self):
        grid = read_table(BASELINES / "candidates.csv") + read_table(ADVANCED / "candidates.csv")
        self.assertEqual(len(grid), 23)
        self.assertEqual(len(self.choices), 8)
        for r in self.choices:
            options = [c for c in grid if c["method"] == r["method"]]
            best = min(options, key=lambda c: (float(c["MAE"]), c["settings"], float(c["weight"])))
            self.assertEqual(r["settings"], best["settings"])
            self.assertEqual(float(r["weight"]), float(best["weight"]))
            self.assertAlmostEqual(float(r["validation_MAE"]), float(best["MAE"]))
        winner = min((r for r in grid if r["method"] in ADVANCED_NAMES),
                     key=lambda r: float(r["MAE"]))
        self.assertEqual([r["method"] for r in self.choices if r["selected"] == "True"],
                         [winner["method"]])
        self.assertEqual(self.selected, winner["method"])

    def test_holdout_dates_and_market_coverage(self):
        expected = {f"2026-{i:02d}": 51 for i in range(1, 12)}
        self.assertEqual(Counter(r["target_month"] for r in self.predictions), expected)
        self.assertEqual(len({(r["target_month"], r["market"]) for r in self.predictions}), 561)
        for r in self.predictions:
            self.assertEqual(r["as_of"], shift_month(r["target_month"], -HORIZON))
            self.assertEqual(int(r["actual"]), self.panel[r["target_month"]][r["market"]])

    def test_invalid_dates_and_duplicate_rows_are_rejected(self):
        for broken in [self.test[:-1], self.test + [self.test[0]],
                       [dict(self.test[0], as_of="2025-12")] + self.test[1:]]:
            with self.assertRaises(ValueError):
                holdout_rows(broken, self.panel)

    def test_refit_is_separate_from_evaluation(self):
        self.assertEqual((self.evaluation["trained_through"], self.evaluation["training_rows"]),
                         (CUTOFF, 1581))
        self.assertEqual((self.deployment["trained_through"], self.deployment["training_rows"]),
                         ("2026-11", 2193))
        for key in ("method", "weight", "settings", "features", "markets"):
            self.assertEqual(self.deployment[key], self.evaluation[key])
        with self.assertRaises(ValueError):
            predict_counts(self.deployment, self.test)

    def test_replay_historical_forecast_without_targets(self):
        inputs = [{k: v for k, v in r.items() if k != "actual"} for r in self.test]
        self.assertEqual(list(feature_frame(inputs).columns), FEATURES)
        replay = predict_counts(self.evaluation, inputs)
        np.testing.assert_allclose(replay, column(self.predictions, self.selected), atol=1e-8)

    def test_all_eight_market_scores(self):
        self.assertEqual({r["method"] for r in self.scores}, ADVANCED_NAMES | REFERENCE_NAMES)
        actual = column(self.predictions, "actual")
        for row in self.scores:
            self.assertEqual(int(row["n"]), len(actual))
            forecast_values = column(self.predictions, row["method"])
            self.assertTrue((forecast_values >= 0).all())
            errors = forecast_values - actual
            self.assertAlmostEqual(float(row["MAE"]), abs(errors).mean())
            self.assertAlmostEqual(float(row["RMSE"]), np.sqrt((errors ** 2).mean()))
            self.assertAlmostEqual(float(row["WAPE"]), 100 * abs(errors).sum() / actual.sum())
            self.assertAlmostEqual(float(row["Bias"]), errors.mean())

    def test_national_totals_use_unrounded_counts(self):
        national = read_table(OUTPUT / "national_test.csv")
        self.assertEqual(len(national), 11)
        for row in national:
            month = row["target_month"]
            subset = [r for r in self.predictions if r["target_month"] == month]
            self.assertEqual(int(row["actual"]), sum(self.panel[month].values()))
            for spec in self.choices:
                name = spec["method"]
                self.assertAlmostEqual(float(row[name]), column(subset, name).sum())
        for row in read_table(OUTPUT / "national_metrics.csv"):
            actual = column(national, "actual")
            errors = abs(actual - column(national, row["method"]))
            self.assertAlmostEqual(float(row["WAPE"]), 100 * errors.sum() / actual.sum())

    def test_market_diagnostics(self):
        report = read_table(OUTPUT / "by_market.csv")
        self.assertEqual(len(report), 51)
        for row in report:
            data = [r for r in self.predictions if r["market"] == row["market"]]
            errors = column(data, self.selected) - column(data, "actual")
            self.assertEqual(len(data), 11)
            self.assertAlmostEqual(float(row["MAE"]), abs(errors).mean())
            self.assertAlmostEqual(float(row["worst_error"]), errors[np.argmax(abs(errors))])

    def test_forecast_reproduces_saved_counts(self):
        future = forecast(self.deployment, self.panel)
        saved = read_table(OUTPUT / "forecast.csv")
        self.assertEqual(len(saved), 51)
        self.assertEqual({r["target_month"] for r in saved}, {"2027-01"})
        self.assertEqual([r["market"] for r in saved], [r["market"] for r in future])
        estimates = column(future, "forecast")
        np.testing.assert_allclose(estimates, column(saved, "forecast"), atol=1e-8)
        self.assertAlmostEqual(self.summary["national_forecast"], estimates.sum())
        self.assertEqual(self.summary["same_month_last_year"], sum(self.panel["2026-01"].values()))
        with self.assertRaises(ValueError):
            forecast(self.evaluation, self.panel)

    def test_importance_and_chart(self):
        groups = read_table(OUTPUT / "importance.csv")
        self.assertCountEqual([k for r in groups for k in r["predictors"].split()], FEATURES)
        selected = next(r for r in self.scores if r["method"] == self.selected)
        for r in groups:
            self.assertEqual(int(r["repeats"]), 25)
            self.assertAlmostEqual(float(r["original_MAE"]), float(selected["MAE"]))
        with (OUTPUT / "actual_vs_predicted.png").open("rb") as image:
            self.assertEqual(image.read(8), bytes.fromhex("89504e470d0a1a0a"))
