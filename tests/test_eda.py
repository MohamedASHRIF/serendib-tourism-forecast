"""Checks for time coverage, seasonality and market comparisons."""

import unittest

from explore_data import load_arrivals, market_table, national_tables, percent_change, seasonality


class ExplorationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_arrivals()
        cls.monthly, cls.yearly = national_tables(cls.data)
        cls.markets = market_table(cls.data)

    def test_month_range_and_peak(self):
        self.assertEqual(len(self.monthly), 59)
        self.assertEqual(self.monthly[0]["month"], "2022-01")
        self.assertEqual(self.monthly[-1]["month"], "2026-11")
        peak = max(self.monthly, key=lambda row: row["arrivals"])
        self.assertEqual((peak["month"], peak["arrivals"]), ("2026-02", 279328))
        self.assertTrue(all(r["change_pct"] is None for r in self.monthly[:12]))

    def test_compare_the_same_eleven_months(self):
        previous, current = self.yearly[-2:]
        self.assertEqual(previous["jan_nov"], 2_103_593)
        self.assertEqual(previous["full_year"], previous["jan_nov"] + 258_928)
        self.assertEqual(current["jan_nov"], 2_082_843)
        self.assertIsNone(current["full_year"])
        self.assertEqual(current["jan_nov_change_pct"], -0.99)
        self.assertEqual(sum(row["difference"] for row in self.monthly[-11:]), -20_750)

    def test_season_index_is_centred_on_100(self):
        rows = seasonality(self.monthly)
        self.assertEqual(len(rows), 12)
        for key in ("2022", "2023", "2024", "2025", "mean_index"):
            self.assertAlmostEqual(sum(r[key] for r in rows) / 12, 100, delta=0.01)
        self.assertEqual(max(rows, key=lambda row: row["mean_index"])["month"], "Dec")
        self.assertEqual(min(rows, key=lambda row: row["mean_index"])["month"], "May")

    def test_seasonality_excludes_incomplete_year(self):
        self.assertEqual(seasonality(self.monthly), seasonality(self.monthly[:-11]))

    def test_market_totals_and_ranking(self):
        self.assertEqual(sum(r["jan_nov_2026"] for r in self.markets), self.yearly[-1]["jan_nov"])
        self.assertEqual(len(self.markets), 194)
        first = self.markets[0]
        self.assertEqual(first["market"], "India")
        self.assertEqual(first["jan_nov_2026"], 567_721)
        self.assertEqual(first["share_pct"], 27.26)
        self.assertEqual(first["change_pct"], 19.57)

    def test_missing_or_zero_baselines_are_undefined(self):
        self.assertIsNone(percent_change(20, 0))
        self.assertIsNone(percent_change(20, None))
        self.assertEqual(percent_change(0, 20), -100)
        data = {month: counts.copy() for month, counts in self.data.items()}
        del data["2025-03"]["India"]
        india = market_table(data)[0]
        self.assertIsNone(india["jan_nov_2025"])
        self.assertIsNone(india["change_pct"])

    def test_partial_current_market_is_detected(self):
        data = {month: counts.copy() for month, counts in self.data.items()}
        del data["2026-07"]["India"]
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            market_table(data)
