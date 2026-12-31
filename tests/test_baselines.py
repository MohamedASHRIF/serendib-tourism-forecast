"""Run python train_baselines.py before checking the saved validation results."""

from math import sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from arrival_data import DATA, read_table, save_csv
from evaluation import (CUTOFF, FOLD_STARTS, column, development_rows, inputs,
                        response, score, split_by_time, to_counts)
from train_baselines import OUTPUT, RULES


class BaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all_rows = read_table(DATA / "model_table.csv")
        cls.rows = development_rows(cls.all_rows)
        cls.metrics = read_table(OUTPUT / "metrics.csv")
        cls.predictions = read_table(OUTPUT / "predictions.csv")

    def test_nested_report_directory(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "results" / "baselines" / "test.csv"
            save_csv(path, [{"check": "yes"}])
            self.assertEqual(read_table(path), [{"check": "yes"}])

    def test_future_labels_cannot_change_development_rows(self):
        self.assertEqual(CUTOFF, "2025-11")
        self.assertEqual(len(self.rows), 1581)
        changed = [dict(r, actual="9000000") if r["target_month"] > CUTOFF else r
                   for r in self.all_rows]
        self.assertEqual(development_rows(changed), self.rows)
        with self.assertRaises(ValueError):
            split_by_time(self.rows, "2025-09")

    def test_time_windows(self):
        seen = set()
        for start, size in zip(FOLD_STARTS, [714, 918, 1122, 1326]):
            train, valid = split_by_time(self.rows, start)
            self.assertEqual(len(train), size)
            self.assertEqual(len(valid), 204)
            self.assertEqual(train[-1]["target_month"], valid[0]["as_of"])
            dates = {r["target_month"] for r in valid}
            self.assertEqual(len(dates), 4)
            self.assertTrue(seen.isdisjoint(dates))
            seen.update(dates)
        self.assertEqual(len(seen), 16)

    def test_duplicate_and_wrong_cutoff_rejected(self):
        with self.assertRaises(ValueError):
            development_rows(self.all_rows + [self.rows[0]])
        wrong = [dict(self.rows[0], as_of="2023-04")] + self.rows[1:]
        with self.assertRaises(ValueError):
            development_rows(wrong)

    def test_inputs_ignore_target_and_references(self):
        example = self.rows[0]
        altered = dict(example, actual="0", anchor="999999", latest="1", seasonal="2")
        self.assertEqual(inputs([example]).shape, (1, 18))
        np.testing.assert_array_equal(inputs([example]), inputs([altered]))

    def test_log_adjustment_round_trip(self):
        actual = column(self.rows, "actual")
        correction = response(self.rows)
        np.testing.assert_allclose(to_counts(self.rows, correction, 1), actual, atol=1e-8)
        np.testing.assert_allclose(to_counts(self.rows, correction, 0), column(self.rows, "anchor"))
        self.assertEqual(float(to_counts(self.rows[:1], [-100], 1)[0]), 0)

    def test_metrics_on_known_numbers(self):
        result = score([0, 2, 4], [0, 1, 5])
        self.assertAlmostEqual(result["MAE"], 2 / 3)
        self.assertAlmostEqual(result["RMSE"], sqrt(2 / 3))
        self.assertAlmostEqual(result["WAPE"], 100 / 3)
        self.assertAlmostEqual(result["R2"], 0.75)
        self.assertAlmostEqual(result["sMAPE"], 200 * (1 / 3 + 1 / 9) / 3)
        self.assertAlmostEqual(result["Bias"], 0)
        with self.assertRaises(ValueError):
            score([1, 2], [1, -1])

    def test_saved_candidates_and_best_settings(self):
        grid = read_table(OUTPUT / "candidates.csv")
        folds = read_table(OUTPUT / "folds.csv")
        self.assertEqual((len(grid), len(folds), len(self.metrics)), (11, 44, 5))
        self.assertEqual({r["method"] for r in self.metrics}, set(RULES) | {"Ridge", "Random forest"})
        self.assertTrue(all(r["end"] <= CUTOFF for r in folds))
        for item in self.metrics:
            best = min(float(r["MAE"]) for r in grid if r["method"] == item["method"])
            self.assertAlmostEqual(float(item["MAE"]), best)

    def test_validation_rows_match_their_original_counts(self):
        expected = {(r["target_month"], r["market"]): r for r in self.rows
                    if "2024-08" <= r["target_month"] <= CUTOFF}
        self.assertEqual(len(self.predictions), 816)
        for row in self.predictions:
            source = expected.pop((row["target_month"], row["market"]))
            self.assertEqual(row["actual"], source["actual"])
            self.assertEqual(row["as_of"], source["as_of"])
            for method, key in RULES.items():
                self.assertAlmostEqual(float(row[method]), float(source[key]))
        self.assertFalse(expected)

    def test_recompute_scores_from_predictions(self):
        y = column(self.predictions, "actual")
        for item in self.metrics:
            p = column(self.predictions, item["method"])
            self.assertTrue(np.isfinite(p).all() and (p >= 0).all())
            error = p - y
            self.assertAlmostEqual(float(item["MAE"]), abs(error).mean())
            self.assertAlmostEqual(float(item["RMSE"]), sqrt((error ** 2).mean()))
            self.assertAlmostEqual(float(item["WAPE"]), 100 * abs(error).sum() / y.sum())
            self.assertAlmostEqual(float(item["R2"]), 1 - sum(error ** 2) / sum((y - y.mean()) ** 2))
