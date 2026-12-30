"""Run clean_data.py once, then use python -m unittest discover -s tests -v."""

import unittest
from collections import Counter

from clean_data import DATA, OUTPUT, check_blank, market_name, read_csv


class CleaningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read_csv(OUTPUT / "country_month.csv")
        cls.monthly = read_csv(OUTPUT / "monthly_audit.csv")
        cls.fills = read_csv(OUTPUT / "missing_audit.csv")

    def test_coverage_against_step_2(self):
        observed = Counter(row["month"][:4] for row in self.rows)
        expected = {r["year"]: int(r["country_month_cells"])
                    for r in read_csv(DATA / "source_summary.csv")}
        self.assertEqual(dict(observed), expected)
        self.assertEqual(len(self.rows), 11_314)
        self.assertEqual(self.rows[0]["month"], "2022-01")
        self.assertEqual(self.rows[-1]["month"], "2026-11")

    def test_unique_market_months(self):
        keys = {(row["month"], row["market"]) for row in self.rows}
        self.assertEqual(len(keys), len(self.rows))
        self.assertTrue(all(row["market"] and row["source_label"] and
                            int(row["arrivals"]) >= 0 for row in self.rows))

    def test_monthly_totals_from_saved_records(self):
        sums = Counter()
        for row in self.rows:
            sums[row["month"]] += int(row["arrivals"])
        self.assertEqual(len(sums), 59)
        self.assertEqual(sorted(sums), [row["month"] for row in self.monthly])
        for row in self.monthly:
            self.assertEqual(sums[row["month"]], int(row["published"]))
            self.assertEqual(int(row["published"]), int(row["calculated"]))
            self.assertEqual(int(row["difference"]), 0)

    def test_inferred_zeros_are_traceable(self):
        flags = [r for r in self.rows if r["inferred_zero"] == "1"]
        self.assertEqual(len(flags), 2)
        self.assertTrue(all(r["arrivals"] == "0" for r in flags))
        self.assertEqual([(r["market"], r["month"]) for r in flags],
                         [("Guatemala", "2022-07"), ("Papua New Guinea", "2023-05")])
        self.assertEqual([(r["market"], r["month"]) for r in self.fills],
                         [(r["market"], r["month"]) for r in flags])
        for row in self.fills:
            self.assertEqual(row["known_row_sum"], row["row_total"])
            self.assertEqual(row["known_month_sum"], row["month_total"])
            self.assertEqual(row["filled_value"], "0")

    def test_blank_needs_both_totals(self):
        self.assertEqual(check_blank([2, None], [None, 5], 2, 5), (2, 5))
        for row_total, month_total in [(3, 5), (2, 6), (3, 6)]:
            with self.assertRaises(ValueError):
                check_blank([2, None], [None, 5], row_total, month_total)

    def test_ambiguous_blanks_require_review(self):
        with self.assertRaises(ValueError):
            check_blank([None, None], [None, 5], 0, 5)
        with self.assertRaises(ValueError):
            check_blank([2, None], [None, None], 2, 0)

    def test_name_mapping_preserves_ambiguous_labels(self):
        aliases = {r["source_name"]: r["market"]
                   for r in read_csv(DATA / "market_aliases.csv")}
        self.assertEqual(market_name(" Viet  Nam ", aliases), "Vietnam")
        self.assertEqual(market_name("South Africa-Zuid Afrika", aliases), "South Africa")
        self.assertEqual(market_name("Congo", aliases), "Congo")
        self.assertNotEqual(market_name("Republic Of Zimbabwe", aliases),
                            market_name("Zimbabwe", aliases))


if __name__ == "__main__":
    unittest.main()
