"""Test the modelling data after running python build_features.py."""

import math
import unittest
from collections import Counter

from arrival_data import DATA, load_arrivals, read_table
from build_features import (FEATURES, OTHER, build_examples, build_panel,
                            features_for, select_markets, shift_month)


class FeatureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.arrivals = load_arrivals()
        cls.panel = build_panel(cls.arrivals)
        cls.rows = build_examples(cls.panel)

    def test_grouping_preserves_monthly_totals(self):
        self.assertEqual(len(self.panel), 59)
        for month, groups in self.panel.items():
            self.assertEqual(len(groups), 51)
            self.assertIn(OTHER, groups)
            self.assertEqual(sum(groups.values()), sum(self.arrivals[month].values()))

    def test_later_growth_cannot_change_2022_ranking(self):
        changed = {date: row.copy() for date, row in self.arrivals.items()}
        changed["2026-11"]["New market"] = 1_000_000
        self.assertEqual(select_markets(changed), select_markets(self.arrivals))
        self.assertEqual(select_markets(changed)[0], "India")
        self.assertNotIn("New market", select_markets(changed))

    def test_missing_market_is_not_silently_zero(self):
        changed = {date: row.copy() for date, row in self.arrivals.items()}
        del changed["2024-03"]["India"]
        with self.assertRaisesRegex(ValueError, "Missing named market"):
            build_panel(changed)

    def test_schema_and_dates(self):
        self.assertEqual(len(self.rows), 2193)
        self.assertEqual(len(self.rows[0]), 25)
        self.assertEqual(len(set(FEATURES)), 18)
        self.assertFalse(set(FEATURES) & {"target_month", "as_of", "market", "actual",
                                         "anchor", "seasonal", "latest"})
        targets = Counter(r["target_month"] for r in self.rows)
        self.assertEqual((min(targets), max(targets)), ("2023-05", "2026-11"))
        self.assertEqual(len(targets), 43)
        self.assertEqual(set(targets.values()), {51})
        for row in self.rows:
            self.assertEqual(shift_month(row["as_of"], 2), row["target_month"])
            self.assertTrue(all(math.isfinite(row[name]) for name in FEATURES))

    def test_first_india_example(self):
        first = self.rows[0]
        self.assertEqual((first["target_month"], first["market"]), ("2023-05", "India"))
        self.assertEqual(first["as_of"], "2023-03")
        self.assertEqual(first["latest"], 18959)
        self.assertEqual(first["seasonal"], 5562)
        self.assertEqual(first["actual"], 23016)
        self.assertAlmostEqual(first["anchor"], 0.8 * 5562 + 0.2 * (13759 + 13714 + 18959) / 3)

    def test_target_and_later_observations_cannot_leak(self):
        # A January 2026 forecast can see November 2025, but nothing later.
        original = features_for(self.panel, "2026-01")
        truncated = {date: groups for date, groups in self.panel.items() if date <= "2025-11"}
        self.assertEqual(original, features_for(truncated, "2026-01"))
        changed = {date: groups.copy() for date, groups in self.panel.items()}
        for date in changed:
            if date > "2025-11":
                changed[date]["India"] += 9_000_000
        self.assertEqual(original, features_for(changed, "2026-01"))
        changed["2025-11"]["India"] += 100
        self.assertNotEqual(original, features_for(changed, "2026-01"))

    def test_future_inputs_need_no_target_count(self):
        row = features_for(self.panel, "2027-01")[0]
        self.assertEqual((row["market"], row["as_of"]), ("India", "2026-11"))
        self.assertNotIn("actual", row)
        self.assertEqual((row["latest"], row["seasonal"]), (68096, 52061))
        self.assertAlmostEqual(row["anchor"], 53798.0)
        self.assertEqual(features_for(self.panel, "2024-02")[0]["days"], 29)

    def test_history_gaps_are_rejected(self):
        broken = self.panel.copy()
        del broken["2026-08"]
        with self.assertRaisesRegex(ValueError, "Missing history"):
            features_for(broken, "2027-01")
        with self.assertRaisesRegex(ValueError, "no gaps"):
            build_examples(broken)

    def test_saved_csv_files_match_rebuilt_rows(self):
        panel = read_table(DATA / "panel.csv")
        table = read_table(DATA / "model_table.csv")
        self.assertEqual(len(panel), len(self.panel))
        self.assertEqual(len(table), len(self.rows))
        for row in panel:
            groups = self.panel[row["month"]]
            self.assertEqual({k: int(v) for k, v in row.items() if k != "month"}, groups)
        for row, expected in zip(table, self.rows):
            self.assertEqual(set(row), set(expected))
            for key, value in expected.items():
                if isinstance(value, str):
                    self.assertEqual(row[key], value)
                else:
                    self.assertAlmostEqual(float(row[key]), value, places=9)
