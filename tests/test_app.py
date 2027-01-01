"""Run the model locally and check the read-only dashboard on an unused port."""

from contextlib import redirect_stderr
from copy import deepcopy
from http.client import HTTPConnection
from io import StringIO
import json
from math import fsum
from threading import Thread
import unittest

from app import ASSETS, parse_scenario, server
from arrival_data import load_arrivals, read_table
from build_features import build_panel
from dashboard import FINAL, dashboard_data, load_dashboard, scenario
from forecast_model import forecast, forecast_in_panel_order, load_model


def saved_forecasts():
    return {r["market"]: float(r["forecast"]) for r in read_table(FINAL / "forecast.csv")}


def india_plus_ten(model, panel):
    """Build the known input independently of the dashboard and HTTP routes."""
    adjusted = deepcopy(panel)
    adjusted["2026-11"]["India"] = 74906
    by_market = {r["market"]: r["forecast"] for r in forecast(model, adjusted)}
    return [by_market[name] for name in panel["2026-11"]]


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model, cls.panel, cls.data = load_dashboard()

    def test_baseline_reproduces_all_saved_forecasts(self):
        saved = saved_forecasts()
        values = forecast_in_panel_order(self.model, self.panel)
        self.assertEqual(len(values), 51)
        for i, name in enumerate(self.data["markets"]):
            self.assertAlmostEqual(values[i], saved[name], places=6)
        self.assertAlmostEqual(fsum(values), self.data["summary"]["national_forecast"], places=6)

    def test_india_demonstration_and_reset(self):
        before = deepcopy(self.panel)
        index = self.data["markets"].index("India")
        baseline = self.data["baseline"]
        self.assertEqual(index, 0)
        self.assertEqual(baseline["latest"][index], 68096)
        self.assertAlmostEqual(baseline["forecast"][index], saved_forecasts()["India"], places=6)
        changed = scenario(self.model, self.panel, index, 10)
        self.assertEqual(changed["latest"][index], 74906)
        expected = india_plus_ten(self.model, before)
        self.assertEqual(len(changed["forecast"]), 51)
        for actual, direct in zip(changed["forecast"], expected, strict=True):
            self.assertAlmostEqual(actual, direct, places=6)
        self.assertEqual(changed["latest"][1:], baseline["latest"][1:])
        self.assertEqual(self.panel, before)
        self.assertEqual(scenario(self.model, self.panel, index, 0), baseline)

    def test_all_markets_both_percent_limits(self):
        observed = self.data["baseline"]["latest"]
        for pct in (-30, 30):
            result = scenario(self.model, self.panel, -1, pct)
            self.assertEqual(result["latest"], [(x*(100+pct)+50)//100 for x in observed])
            self.assertTrue(all(v >= 0 for v in result["forecast"]))

    def test_wrong_types_and_out_of_bounds(self):
        for market, shift in [(-2, 0), (51, 0), (False, 10), (0, True), (0, 0.1),
                              ("India", 5), (-1, 31), (0, -31)]:
            with self.subTest(market=market, shift=shift), self.assertRaises(ValueError):
                scenario(self.model, self.panel, market, shift)

    def test_reject_inconsistent_model(self):
        stale = dict(self.model, trained_through="2025-11")
        with self.assertRaises(ValueError):
            dashboard_data(stale, self.panel)

    def test_history_and_method_alignment(self):
        self.assertEqual(len(self.data["months"]), 59)
        self.assertEqual(self.data["months"][-1], "2026-11")
        self.assertEqual(self.data["summary"]["forecast_month"], "2027-01")
        self.assertEqual(len(self.data["metrics"]), 8)
        test = self.data["test"]
        self.assertEqual(len(test["months"]), 11)
        national = read_table(FINAL / "national_test.csv")
        for i, month in enumerate(test["months"]):
            self.assertEqual(national[i]["target_month"], month)
            for method, series in test["estimates"].items():
                self.assertEqual(len(series[i]), 51)
                self.assertAlmostEqual(fsum(series[i]), float(national[i][method]), places=6)


class LocalServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = server(0)
        cls.thread = Thread(target=cls.http.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.thread.join(timeout=2)

    def get(self, path, expected=200):
        with redirect_stderr(StringIO()):
            client = HTTPConnection("127.0.0.1", self.http.server_port, timeout=10)
            try:
                client.request("GET", path)
                response = client.getresponse()
                self.assertEqual(response.status, expected)
                body = response.read()
                self.assertEqual(int(response.getheader("Content-Length")), len(body))
                return body
            finally:
                client.close()

    def test_loopback_and_health(self):
        self.assertEqual(self.http.server_address[0], "127.0.0.1")
        self.assertEqual(json.loads(self.get("/health"))["status"], "ok")

    def test_static_files_and_app_data(self):
        self.assertIn(b"Serendib", self.get("/"))
        for path in ASSETS:
            self.assertTrue(self.get("/" + path))
        data = json.loads(self.get("/api/data"))
        self.assertEqual(len(data["markets"]), 51)
        summary = json.loads((FINAL / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(len(data["baseline"]["forecast"]), 51)
        self.assertAlmostEqual(fsum(data["baseline"]["forecast"]),
                               float(summary["national_forecast"]), places=6)

    def test_forecast_and_default(self):
        a = json.loads(self.get("/api/forecast?market=0&shift=10"))
        panel = build_panel(load_arrivals())
        self.assertEqual(next(iter(panel["2026-11"])), "India")
        expected = india_plus_ten(load_model(), panel)
        self.assertEqual(len(a["forecast"]), 51)
        for actual, direct in zip(a["forecast"], expected, strict=True):
            self.assertAlmostEqual(actual, direct, places=6)
        self.assertEqual(a["latest"][0], 74906)
        b = json.loads(self.get("/api/forecast"))
        self.assertEqual(b["latest"][0], 68096)
        self.assertAlmostEqual(b["forecast"][0], saved_forecasts()["India"], places=6)
        self.assertEqual(parse_scenario("shift=-3&market=50"), (50, -3))

    def test_invalid_requests(self):
        for query in ("market=51", "shift=2.5", "shift=", "market=0&market=1",
                      "extra=0", "shift=31", "market=India", "shift=-31", "shift"):
            with self.subTest(query=query):
                self.assertIn("error", json.loads(self.get("/api/forecast?" + query, 400)))

    def test_private_files_are_not_served(self):
        for path in ("/models/deployment.pkl", "/.git/config", "/app.py", "/data/raw/2026.xlsx"):
            self.get(path, 404)
