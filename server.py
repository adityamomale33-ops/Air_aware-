"""AirAware HTTP Server & REST API serving both Web/PWA frontend and Mobile clients."""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import db
from aqi_engine import (
    HEALTH_PROFILES,
    POLLUTANT_META,
    assess_health_risk,
    compute_overall_aqi,
    estimate_pollution_sources,
)
from data_provider import PRESET_CITIES, get_city_bundle, search_cities
from ml_predictor import generate_ml_forecast, simulate_what_if

FRONTEND_DIR = os.path.abspath(os.path.join(BACKEND_DIR, "..", "frontend"))

mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("application/javascript", ".js")


class AirAwareHandler(BaseHTTPRequestHandler):
    """Handles static PWA assets and JSON REST API endpoints."""

    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        # Clean concise server logs
        sys.stdout.write(f"[AirAware] {self.address_string()} - {format % args}\n")

    def _send_cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._send_cors()
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self._send_cors()
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path.startswith("/api/"):
            self._handle_api_get(path, qs)
            return

        self._serve_static(path)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json_body()
        except Exception as exc:
            self._send_json(400, {"error": f"Invalid JSON payload: {exc}"})
            return

        if path == "/api/simulate":
            lat = float(body.get("lat", 18.5204))
            lon = float(body.get("lon", 73.8567))
            city = str(body.get("city", "Pune"))
            profile = str(body.get("profile", "general"))
            bundle = get_city_bundle(city, lat, lon)
            sim = simulate_what_if(
                base_pollutants=bundle["current_pollutants"],
                base_weather=bundle["weather"],
                traffic_delta_pct=float(body.get("traffic_delta_pct", 0)),
                industrial_delta_pct=float(body.get("industrial_delta_pct", 0)),
                wind_delta_kmh=float(body.get("wind_delta_kmh", 0)),
                green_cover_pct=float(body.get("green_cover_pct", 0)),
                profile_key=profile,
            )
            self._send_json(200, sim)
            return

        if path == "/api/preferences":
            updated = db.update_preferences(body)
            self._send_json(200, {"preferences": updated})
            return

        if path == "/api/locations":
            name = str(body.get("name", "")).strip()
            if not name:
                self._send_json(400, {"error": "Location name is required"})
                return
            locs = db.add_location(
                name=name,
                country=str(body.get("country", "")),
                lat=float(body.get("lat", 0.0)),
                lon=float(body.get("lon", 0.0)),
            )
            self._send_json(201, {"locations": locs})
            return

        if path == "/api/health-logs":
            logs = db.add_health_log(
                city=str(body.get("city", "Pune")),
                aqi=int(body.get("aqi", 50)),
                exposure_minutes=int(body.get("exposure_minutes", 30)),
                symptoms=str(body.get("symptoms", "None")),
                notes=str(body.get("notes", "")),
            )
            self._send_json(201, {"logs": logs})
            return

        if path == "/api/reports":
            area = str(body.get("area", "")).strip()
            desc = str(body.get("description", "")).strip()
            if not area or not desc:
                self._send_json(400, {"error": "Area and description are required"})
                return
            reports = db.add_report(
                city=str(body.get("city", "Pune")),
                area=area,
                category=str(body.get("category", "Smoke / Burning")),
                severity=str(body.get("severity", "Moderate")),
                description=desc,
            )
            self._send_json(201, {"reports": reports})
            return

        self._send_json(404, {"error": "Endpoint not found"})

    def do_DELETE(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        if parsed.path == "/api/locations":
            loc_id = int(qs.get("id", ["0"])[0])
            locs = db.delete_location(loc_id)
            self._send_json(200, {"locations": locs})
            return
        self._send_json(404, {"error": "Endpoint not found"})

    def _handle_api_get(self, path: str, qs: dict[str, list[str]]) -> None:
        if path == "/api/health":
            self._send_json(200, {"status": "ok", "service": "AirAware API", "version": "1.0.0"})
            return

        if path == "/api/cities":
            q = qs.get("q", [""])[0]
            self._send_json(200, {"cities": search_cities(q)})
            return

        if path == "/api/air-quality":
            prefs = db.get_preferences()
            city = qs.get("city", [prefs.get("default_city", "Pune")])[0]
            lat = float(qs.get("lat", [prefs.get("default_lat", 18.5204)])[0])
            lon = float(qs.get("lon", [prefs.get("default_lon", 73.8567)])[0])
            profile = qs.get("profile", [prefs.get("health_profile", "general")])[0]
            hours = int(qs.get("hours", ["24"])[0])

            bundle = get_city_bundle(city, lat, lon)
            aqi_info = compute_overall_aqi(bundle["current_pollutants"])
            sources = estimate_pollution_sources(bundle["current_pollutants"], bundle["weather"])
            health = assess_health_risk(aqi_info, bundle["current_pollutants"], profile_key=profile)
            forecast = generate_ml_forecast(
                history_rows=bundle["history_rows"],
                future_weather=bundle["future_weather"],
                current_pollutants=bundle["current_pollutants"],
                hours=hours,
            )

            pollutant_cards = []
            for key, meta in POLLUTANT_META.items():
                val = bundle["current_pollutants"].get(key, 0.0)
                sub = aqi_info["sub_indices"].get(key, 0)
                pollutant_cards.append(
                    {
                        "key": key,
                        "value": val,
                        "sub_aqi": sub,
                        **meta,
                    }
                )

            alert_triggered = aqi_info["aqi"] >= int(prefs.get("alert_threshold", 100))

            self._send_json(
                200,
                {
                    "location": bundle["location"],
                    "source_mode": bundle["source_mode"],
                    "aqi": aqi_info,
                    "weather": bundle["weather"],
                    "pollutants": pollutant_cards,
                    "sources": sources,
                    "health": health,
                    "forecast": forecast,
                    "history_24h": bundle["history_rows"][-24:],
                    "profiles": HEALTH_PROFILES,
                    "alert_triggered": alert_triggered,
                    "alert_threshold": int(prefs.get("alert_threshold", 100)),
                },
            )
            return

        if path == "/api/forecast":
            city = qs.get("city", ["Pune"])[0]
            lat = float(qs.get("lat", ["18.5204"])[0])
            lon = float(qs.get("lon", ["73.8567"])[0])
            hours = int(qs.get("hours", ["24"])[0])
            bundle = get_city_bundle(city, lat, lon)
            forecast = generate_ml_forecast(
                bundle["history_rows"], bundle["future_weather"], bundle["current_pollutants"], hours=hours
            )
            self._send_json(200, forecast)
            return

        if path == "/api/compare":
            saved = db.list_locations()
            targets = saved[:6] if saved else PRESET_CITIES[:6]
            rows = []
            for loc in targets:
                bundle = get_city_bundle(loc["name"], float(loc["lat"]), float(loc["lon"]))
                aqi_info = compute_overall_aqi(bundle["current_pollutants"])
                rows.append(
                    {
                        "name": loc["name"],
                        "country": loc.get("country", ""),
                        "lat": loc["lat"],
                        "lon": loc["lon"],
                        "aqi": aqi_info["aqi"],
                        "category": aqi_info["category"]["level"],
                        "color": aqi_info["category"]["color"],
                        "dominant": aqi_info["dominant_label"],
                        "pm2_5": bundle["current_pollutants"]["pm2_5"],
                        "pm10": bundle["current_pollutants"]["pm10"],
                        "wind_speed": bundle["weather"]["wind_speed"],
                        "temperature": bundle["weather"]["temperature"],
                    }
                )
            rows.sort(key=lambda r: r["aqi"], reverse=True)
            self._send_json(200, {"cities": rows})
            return

        if path == "/api/preferences":
            self._send_json(200, {"preferences": db.get_preferences(), "profiles": HEALTH_PROFILES})
            return

        if path == "/api/locations":
            self._send_json(200, {"locations": db.list_locations()})
            return

        if path == "/api/health-logs":
            self._send_json(200, {"logs": db.list_health_logs()})
            return

        if path == "/api/reports":
            city = qs.get("city", [None])[0]
            self._send_json(200, {"reports": db.list_reports(city)})
            return

        self._send_json(404, {"error": "API route not found"})

    def _serve_static(self, req_path: str) -> None:
        clean_path = req_path.split("?")[0].lstrip("/")
        if not clean_path:
            clean_path = "index.html"

        target = os.path.abspath(os.path.join(FRONTEND_DIR, clean_path))
        if not target.startswith(FRONTEND_DIR) or not os.path.isfile(target):
            target = os.path.join(FRONTEND_DIR, "index.html")

        mime_type, _ = mimetypes.guess_type(target)
        mime_type = mime_type or "application/octet-stream"
        if target.endswith(".webmanifest"):
            mime_type = "application/manifest+json"

        with open(target, "rb") as f:
            content = f.read()

        self.send_response(200)
        self.send_header("Content-Type", f"{mime_type}; charset=utf-8" if mime_type.startswith("text/") else mime_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def run_server(host: str = "127.0.0.1", port: int = 8080) -> None:
    db.init_db()
    server = ThreadingHTTPServer((host, port), AirAwareHandler)
    print(f"AirAware server running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down AirAware server.")
        server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the AirAware smart web & mobile backend.")
    parser.add_argument("--host", default=os.environ.get("AIRAWARE_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("AIRAWARE_PORT", "8080")))
    args = parser.parse_args()
    run_server(host=args.host, port=args.port)
