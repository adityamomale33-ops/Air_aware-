"""Automated unit and API integration tests for AirAware."""

import json
import os
import sys
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import db
from aqi_engine import assess_health_risk, compute_overall_aqi, compute_sub_aqi, estimate_pollution_sources
from data_provider import _synthetic_bundle
from ml_predictor import generate_ml_forecast, simulate_what_if
from server import AirAwareHandler


class TestAirAwareEngine(unittest.TestCase):
    def test_epa_sub_aqi_breakpoints(self):
        self.assertEqual(compute_sub_aqi("pm2_5", 9.0), 50)
        self.assertEqual(compute_sub_aqi("pm2_5", 35.4), 100)
        self.assertGreater(compute_sub_aqi("pm2_5", 75.0), 150)

    def test_overall_aqi_and_dominant(self):
        res = compute_overall_aqi({"pm2_5": 65.0, "pm10": 80.0, "no2": 20.0, "o3": 40.0, "so2": 5.0, "co": 200.0})
        self.assertEqual(res["dominant_pollutant"], "pm2_5")
        self.assertEqual(res["category"]["level"], "Unhealthy")

    def test_source_attribution_sums_to_100(self):
        sources = estimate_pollution_sources(
            {"pm2_5": 40.0, "pm10": 95.0, "no2": 48.0, "so2": 12.0, "o3": 65.0, "co": 450.0},
            {"wind_speed": 5.5, "temperature": 30.0, "humidity": 60.0},
        )
        self.assertEqual(sum(s["share_pct"] for s in sources), 100)

    def test_health_risk_sensitivity_profiles(self):
        pollutants = {"pm2_5": 45.0, "pm10": 75.0, "no2": 28.0, "o3": 50.0, "so2": 8.0, "co": 300.0}
        aqi_info = compute_overall_aqi(pollutants)
        gen = assess_health_risk(aqi_info, pollutants, "general")
        asthma = assess_health_risk(aqi_info, pollutants, "asthma")
        self.assertGreaterEqual(asthma["risk_score"], gen["risk_score"])
        self.assertLessEqual(asthma["safe_outdoor_minutes"], gen["safe_outdoor_minutes"])

    def test_ml_forecast_and_what_if(self):
        bundle = _synthetic_bundle("Pune", 18.5204, 73.8567)
        fc = generate_ml_forecast(bundle["history_rows"], bundle["future_weather"], bundle["current_pollutants"], hours=24)
        self.assertEqual(len(fc["points"]), 24)
        for pt in fc["points"]:
            self.assertLessEqual(pt["aqi_low"], pt["aqi"])
            self.assertGreaterEqual(pt["aqi_high"], pt["aqi"])

        sim_clean = simulate_what_if(
            bundle["current_pollutants"],
            bundle["weather"],
            traffic_delta_pct=-50,
            industrial_delta_pct=-40,
            wind_delta_kmh=8,
            green_cover_pct=25,
        )
        self.assertLess(sim_clean["simulated_aqi"], sim_clean["baseline_aqi"])


class TestAirAwareHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), AirAwareHandler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_api_endpoints(self):
        base = f"http://127.0.0.1:{self.port}"
        with urllib.request.urlopen(f"{base}/api/health") as resp:
            data = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(data["status"], "ok")

        with urllib.request.urlopen(f"{base}/api/air-quality?city=Pune&lat=18.5204&lon=73.8567&hours=24") as resp:
            aq = json.loads(resp.read().decode("utf-8"))
            self.assertIn("aqi", aq)
            self.assertIn("forecast", aq)
            self.assertEqual(len(aq["forecast"]["points"]), 24)

        req = urllib.request.Request(
            f"{base}/api/simulate",
            data=json.dumps({"city": "Pune", "traffic_delta_pct": -40, "green_cover_pct": 20}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            sim = json.loads(resp.read().decode("utf-8"))
            self.assertLess(sim["simulated_aqi"], sim["baseline_aqi"])


if __name__ == "__main__":
    unittest.main()
