"""Regression checks for the portable copy of the fitted Extra Trees dashboard."""

import json
from math import exp
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from build_features import features_for
from dashboard import load_dashboard, scenario
from export_offline import export, inline_json, snapshot, substitute


class OfflineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle, cls.panel, cls.data = load_dashboard()
        cls.payload = snapshot(cls.bundle, cls.panel, cls.data)

    def test_saved_tree_splits_replay_scenarios(self):
        # Walk the exported arrays independently of scikit-learn.
        model = self.payload
        for market, shift in [(-1, 0), (self.data["markets"].index("India"), 10),
                              (-1, 10), (3, -30), (50, 30)]:
            with self.subTest(market=market, shift=shift):
                expected = scenario(self.bundle, self.panel, market, shift)
                latest = dict(zip(self.data["markets"], expected["latest"], strict=True))
                changed = {**self.panel, max(self.panel): latest}
                rows = features_for(changed, self.data["summary"]["forecast_month"])
                for row, count in zip(rows, expected["forecast"], strict=True):
                    x = [float(np.float32(row[name])) for name in model["features"]]
                    adjustment = 0.0
                    for tree in model["trees"]:
                        node = tree[0]
                        while len(node) > 1:
                            field, threshold, left, right = node
                            node = tree[left if x[field] <= threshold else right]
                        adjustment += node[0]
                    correction = model["weight"] * adjustment / len(model["trees"])
                    offset = model["offset"]
                    estimate = (row["anchor"] + offset) * exp(correction) - offset
                    self.assertAlmostEqual(max(0, estimate), count, places=6)

    def test_standalone_html_contains_model_and_local_assets(self):
        with TemporaryDirectory() as tmp:
            html = export(Path(tmp) / "nested" / "demo.html").read_text(encoding="utf-8")
        payload = json.loads(html.split('id="snapshot">', 1)[1].split('</script>', 1)[0])
        self.assertEqual(payload["trees"], self.payload["trees"])
        self.assertEqual(payload["data"]["baseline"], self.data["baseline"])
        self.assertEqual(len(payload["trees"]), self.bundle["model"].n_estimators)
        self.assertIn("Offline model", html)
        self.assertIn("SIL OPEN FONT LICENSE", html.upper())
        self.assertEqual(html.count("data:font/ttf;base64,"), 2)
        self.assertIn("data:image/svg+xml;base64,", html)
        for token in ('src="/', 'href="/', "fetch(", "url('/", "from './charts.js'"):
            self.assertNotIn(token, html)

    def test_calendar_and_feature_order(self):
        row = features_for(self.panel, self.data["summary"]["forecast_month"])[0]
        self.assertEqual(self.payload["features"], list(self.bundle["model"].feature_names_in_))
        self.assertEqual(self.payload["calendar"],
                         {k: row[k] for k in ("season_sin", "season_cos", "days")})

    def test_mismatched_features_or_model_are_rejected(self):
        for patch in ({"features": self.bundle["features"][::-1]}, {"model": None}):
            with self.assertRaises(ValueError):
                snapshot({**self.bundle, **patch}, self.panel, self.data)

    def test_inline_json_handles_labels_and_rejects_nonfinite_values(self):
        label = "A </script> & B"
        encoded = inline_json([label])
        self.assertNotIn("<", encoded)
        self.assertEqual(json.loads(encoded), [label])
        with self.assertRaises(ValueError):
            inline_json([float("nan")])

    def test_template_drift_cannot_silently_break_export(self):
        for source in ("no match", "marker marker"):
            with self.assertRaises(ValueError):
                substitute(source, "marker", "new")


if __name__ == "__main__":
    unittest.main()
