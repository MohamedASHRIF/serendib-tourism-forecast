"""Run the baseline and advanced validation scripts before these tests."""

from collections import Counter
import unittest

import numpy as np

from arrival_data import read_table
from build_features import HORIZON, shift_month
from compare_models import compare, validate_reports
from evaluation import CUTOFF, FOLD_STARTS, WEIGHTS
from train_advanced import ADVANCED_NAMES, BASELINES, OUTPUT, REFERENCE_NAMES, advanced_models


class AdvancedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = read_table(OUTPUT / "metrics.csv")
        cls.grid = read_table(OUTPUT / "candidates.csv")
        cls.folds = read_table(OUTPUT / "folds.csv")
        cls.predictions = read_table(OUTPUT / "predictions.csv")
        cls.baselines = read_table(BASELINES / "metrics.csv")
        cls.reference = read_table(BASELINES / "predictions.csv")
        cls.ranking = read_table(OUTPUT / "comparison.csv")

    def test_model_registry_and_weights(self):
        models = advanced_models()
        self.assertEqual(Counter(name for name, _, _ in models), {n: 2 for n in ADVANCED_NAMES})
        expected = {(name, setting, weight) for name, setting, _ in models for weight in WEIGHTS}
        actual = {(r["method"], r["settings"], float(r["weight"])) for r in self.grid}
        self.assertEqual(len(self.grid), 12)
        self.assertEqual(expected, actual)

    def test_time_boundaries(self):
        self.assertEqual(len(self.folds), 48)
        self.assertEqual(Counter(r["start"] for r in self.folds), {m: 12 for m in FOLD_STARTS})
        for row in self.folds:
            self.assertEqual(shift_month(row["train_end"], HORIZON), row["start"])
            self.assertEqual(int(row["valid_n"]), 204)
            self.assertLessEqual(row["end"], CUTOFF)
        self.assertEqual(max(r["target_month"] for r in self.predictions), "2025-11")

    def test_pooled_mae_matches_four_equal_windows(self):
        for candidate in self.grid:
            selected = [r for r in self.folds if all(r[k] == candidate[k]
                        for k in ("method", "settings", "weight"))]
            self.assertEqual({r["start"] for r in selected}, set(FOLD_STARTS))
            self.assertEqual(len(selected), 4)
            self.assertAlmostEqual(sum(float(r["MAE"]) for r in selected) / 4,
                                   float(candidate["MAE"]))

    def test_lowest_error_setting_per_model(self):
        self.assertEqual({r["method"] for r in self.models}, ADVANCED_NAMES)
        for model in self.models:
            options = [r for r in self.grid if r["method"] == model["method"]]
            self.assertEqual(float(model["MAE"]), min(float(r["MAE"]) for r in options))

    def test_same_observations_and_actuals(self):
        old = validate_reports(self.baselines, self.reference, REFERENCE_NAMES)
        new = validate_reports(self.models, self.predictions, ADVANCED_NAMES)
        self.assertEqual(len(new), 816)
        self.assertEqual(old, new)

    def test_invalid_reports_are_rejected(self):
        invalid = [dict(self.predictions[0], as_of="2026-01")] + self.predictions[1:]
        with self.assertRaises(ValueError):
            validate_reports(self.models, invalid, ADVANCED_NAMES)
        changed = [dict(self.models[0], MAE="0")] + self.models[1:]
        with self.assertRaises(ValueError):
            validate_reports(changed, self.predictions, ADVANCED_NAMES)
        with self.assertRaises(ValueError):
            validate_reports(self.models, self.predictions[:-1], ADVANCED_NAMES)

    def test_prediction_errors_independently(self):
        y = np.array([float(r["actual"]) for r in self.predictions])
        for model in self.models:
            p = np.array([float(r[model["method"]]) for r in self.predictions])
            self.assertTrue(np.isfinite(p).all() and (p >= 0).all())
            self.assertAlmostEqual(float(model["MAE"]), abs(y - p).mean())
            self.assertAlmostEqual(float(model["RMSE"]), np.sqrt(((y - p) ** 2).mean()))

    def test_all_eight_methods_ranked_against_best_baseline(self):
        rows = compare(self.baselines, self.models)
        self.assertEqual(len(rows), 8)
        self.assertEqual([r["method"] for r in rows], [r["method"] for r in self.ranking])
        self.assertEqual([int(r["rank"]) for r in self.ranking], list(range(1, 9)))
        errors = [float(r["MAE"]) for r in self.ranking]
        self.assertEqual(errors, sorted(errors))
        minimum = min(self.baselines, key=lambda r: float(r["MAE"]))
        for r in self.ranking:
            self.assertEqual(r["best_baseline"], minimum["method"])
            expected = 100 * (1 - float(r["MAE"]) / float(minimum["MAE"]))
            self.assertAlmostEqual(float(r["mae_reduction_pct"]), expected, delta=0.0001)

    def test_chart_was_written(self):
        with (OUTPUT / "comparison.png").open("rb") as file:
            self.assertEqual(file.read(8), bytes.fromhex("89504e470d0a1a0a"))
