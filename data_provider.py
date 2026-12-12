"""Live Open-Meteo Air Quality & Weather client with caching and offline deterministic fallback."""

from __future__ import annotations

import json
import math
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from typing import Any

PRESET_CITIES: list[dict[str, Any]] = [
    {"name": "Pune", "country": "India", "lat": 18.5204, "lon": 73.8567, "baseline_pm25": 34.0},
    {"name": "Mumbai", "country": "India", "lat": 19.0760, "lon": 72.8777, "baseline_pm25": 42.0},
    {"name": "New Delhi", "country": "India", "lat": 28.6139, "lon": 77.2090, "baseline_pm25": 92.0},
    {"name": "Bengaluru", "country": "India", "lat": 12.9716, "lon": 77.5946, "baseline_pm25": 24.0},
    {"name": "Chennai", "country": "India", "lat": 13.0827, "lon": 80.2707, "baseline_pm25": 27.0},
    {"name": "London", "country": "United Kingdom", "lat": 51.5072, "lon": -0.1276, "baseline_pm25": 11.5},
    {"name": "Tokyo", "country": "Japan", "lat": 35.6762, "lon": 139.6503, "baseline_pm25": 14.0},
    {"name": "New York", "country": "United States", "lat": 40.7128, "lon": -74.0060, "baseline_pm25": 13.0},
    {"name": "Singapore", "country": "Singapore", "lat": 1.3521, "lon": 103.8198, "baseline_pm25": 16.5},
]

_CACHE: dict[str, tuple[float, Any]] = {}
CACHE_TTL_SECONDS = 600


def _http_get_json(url: str, timeout: float = 4.0) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "AirAware/1.0 (Smart Environmental Monitor)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def search_cities(query: str) -> list[dict[str, Any]]:
    """Search global cities via Open-Meteo Geocoding with preset fallback."""
    q = (query or "").strip()
    if not q:
        return PRESET_CITIES

    q_lower = q.lower()
    local_matches = [
        c for c in PRESET_CITIES if q_lower in c["name"].lower() or q_lower in c["country"].lower()
    ]

    try:
        encoded = urllib.parse.urlencode({"name": q, "count": 7, "language": "en", "format": "json"})
        data = _http_get_json(f"https://geocoding-api.open-meteo.com/v1/search?{encoded}", timeout=3.5)
        results = []
        for item in data.get("results", []):
            results.append(
                {
                    "name": item.get("name", q),
                    "country": item.get("country", item.get("admin1", "")),
                    "admin": item.get("admin1", ""),
                    "lat": round(float(item["latitude"]), 4),
                    "lon": round(float(item["longitude"]), 4),
                }
            )
        if results:
            return results
    except Exception:
        pass

    return local_matches or PRESET_CITIES[:5]


def _synthetic_bundle(city_name: str, lat: float, lon: float) -> dict[str, Any]:
    """Generate physics-informed synthetic baseline when offline."""
    preset = next((c for c in PRESET_CITIES if c["name"].lower() == city_name.lower()), None)
    base_pm25 = float(preset["baseline_pm25"]) if preset else (18.0 + abs(lat * 0.45) % 45.0)
    now = datetime.now().replace(minute=0, second=0, microsecond=0)

    history_rows = []
    for h_offset in range(-72, 1):
        dt = now + timedelta(hours=h_offset)
        hr = dt.hour
        diurnal = 1.0 + 0.22 * math.sin(2 * math.pi * (hr - 6) / 24.0) + 0.12 * math.sin(4 * math.pi * hr / 24.0)
        wind = 9.0 + 4.0 * math.sin(2 * math.pi * (hr - 11) / 24.0)
        humidity = 58.0 - 14.0 * math.sin(2 * math.pi * (hr - 11) / 24.0)
        temp = 24.0 + 6.0 * math.sin(2 * math.pi * (hr - 9) / 24.0)
        pm25 = max(3.0, base_pm25 * diurnal * (10.5 / max(5.0, wind)))
        history_rows.append(
            {
                "time": dt.isoformat(),
                "hour": hr,
                "pm2_5": round(pm25, 1),
                "pm10": round(pm25 * 1.82, 1),
                "no2": round(max(4.0, pm25 * 0.72), 1),
                "o3": round(max(18.0, 42.0 + (temp - 20.0) * 2.2), 1),
                "so2": round(max(2.0, pm25 * 0.28), 1),
                "co": round(max(120.0, 220.0 + pm25 * 8.5), 1),
                "wind_speed": round(wind, 1),
                "humidity": round(humidity, 0),
                "temperature": round(temp, 1),
            }
        )

    latest = history_rows[-1]
    future_weather = []
    for f_offset in range(1, 73):
        dt = now + timedelta(hours=f_offset)
        hr = dt.hour
        wind = 9.2 + 4.2 * math.sin(2 * math.pi * (hr - 11) / 24.0)
        humidity = 57.0 - 13.0 * math.sin(2 * math.pi * (hr - 11) / 24.0)
        temp = 24.5 + 5.8 * math.sin(2 * math.pi * (hr - 9) / 24.0)
        future_weather.append(
            {
                "hour": hr,
                "time_label": dt.strftime("%a %H:%M") if f_offset > 24 else dt.strftime("%H:%M"),
                "wind_speed": round(wind, 1),
                "humidity": round(humidity, 0),
                "temperature": round(temp, 1),
            }
        )

    return {
        "location": {"name": city_name, "lat": lat, "lon": lon},
        "source_mode": "Offline Simulation Model",
        "current_pollutants": {
            "pm2_5": latest["pm2_5"],
            "pm10": latest["pm10"],
            "no2": latest["no2"],
            "o3": latest["o3"],
            "so2": latest["so2"],
            "co": latest["co"],
        },
        "weather": {
            "temperature": latest["temperature"],
            "humidity": latest["humidity"],
            "wind_speed": latest["wind_speed"],
            "uv_index": 5.2,
        },
        "history_rows": history_rows,
        "future_weather": future_weather,
    }


def get_city_bundle(city_name: str = "Pune", lat: float = 18.5204, lon: float = 73.8567) -> dict[str, Any]:
    """Fetch live Open-Meteo air quality + weather bundle with 10-min cache & fallback."""
    cache_key = f"{round(lat, 3)}:{round(lon, 3)}"
    now_ts = time.time()
    cached = _CACHE.get(cache_key)
    if cached and (now_ts - cached[0]) < CACHE_TTL_SECONDS:
        bundle = dict(cached[1])
        bundle["location"] = {"name": city_name, "lat": lat, "lon": lon}
        return bundle

    try:
        aq_params = urllib.parse.urlencode(
            {
                "latitude": lat,
                "longitude": lon,
                "current": "pm10,pm2_5,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,ozone,uv_index",
                "hourly": "pm10,pm2_5,nitrogen_dioxide,ozone,sulphur_dioxide,carbon_monoxide",
                "past_days": 3,
                "forecast_days": 3,
                "timezone": "auto",
            }
        )
        wx_params = urllib.parse.urlencode(
            {
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
                "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m",
                "past_days": 3,
                "forecast_days": 3,
                "timezone": "auto",
            }
        )
        aq_data = _http_get_json(f"https://air-quality-api.open-meteo.com/v1/air-quality?{aq_params}", timeout=4.5)
        wx_data = _http_get_json(f"https://api.open-meteo.com/v1/forecast?{wx_params}", timeout=4.5)

        cur_aq = aq_data.get("current", {})
        cur_wx = wx_data.get("current", {})
        h_aq = aq_data.get("hourly", {})
        h_wx = wx_data.get("hourly", {})

        times = h_aq.get("time", [])
        cur_time_str = cur_aq.get("time", "")
        split_idx = len(times) // 2
        if cur_time_str and times:
            cur_prefix = cur_time_str[:13]
            for idx, t in enumerate(times):
                if t[:13] >= cur_prefix:
                    split_idx = idx
                    break

        history_rows = []
        pm25_arr = h_aq.get("pm2_5", [])
        pm10_arr = h_aq.get("pm10", [])
        no2_arr = h_aq.get("nitrogen_dioxide", [])
        o3_arr = h_aq.get("ozone", [])
        so2_arr = h_aq.get("sulphur_dioxide", [])
        co_arr = h_aq.get("carbon_monoxide", [])
        t_arr = h_wx.get("temperature_2m", [])
        rh_arr = h_wx.get("relative_humidity_2m", [])
        w_arr = h_wx.get("wind_speed_10m", [])

        for i in range(max(0, split_idx - 72), min(len(times), split_idx + 1)):
            pm25_v = pm25_arr[i] if i < len(pm25_arr) and pm25_arr[i] is not None else 18.0
            t_str = times[i]
            hr = int(t_str[11:13]) if len(t_str) >= 13 else (i % 24)
            history_rows.append(
                {
                    "time": t_str,
                    "hour": hr,
                    "pm2_5": round(float(pm25_v), 1),
                    "pm10": round(float(pm10_arr[i] if i < len(pm10_arr) and pm10_arr[i] is not None else pm25_v * 1.7), 1),
                    "no2": round(float(no2_arr[i] if i < len(no2_arr) and no2_arr[i] is not None else 18.0), 1),
                    "o3": round(float(o3_arr[i] if i < len(o3_arr) and o3_arr[i] is not None else 40.0), 1),
                    "so2": round(float(so2_arr[i] if i < len(so2_arr) and so2_arr[i] is not None else 6.0), 1),
                    "co": round(float(co_arr[i] if i < len(co_arr) and co_arr[i] is not None else 250.0), 1),
                    "wind_speed": round(float(w_arr[i] if i < len(w_arr) and w_arr[i] is not None else 10.0), 1),
                    "humidity": round(float(rh_arr[i] if i < len(rh_arr) and rh_arr[i] is not None else 55.0), 0),
                    "temperature": round(float(t_arr[i] if i < len(t_arr) and t_arr[i] is not None else 24.0), 1),
                }
            )

        future_weather = []
        for offset, i in enumerate(range(split_idx + 1, min(len(times), split_idx + 73)), start=1):
            t_str = times[i]
            hr = int(t_str[11:13]) if len(t_str) >= 13 else (i % 24)
            try:
                dt = datetime.fromisoformat(t_str)
                lbl = dt.strftime("%a %H:%M") if offset > 24 else dt.strftime("%H:%M")
            except Exception:
                lbl = t_str[11:16] or f"+{offset}h"
            future_weather.append(
                {
                    "hour": hr,
                    "time_label": lbl,
                    "wind_speed": round(float(w_arr[i] if i < len(w_arr) and w_arr[i] is not None else 10.0), 1),
                    "humidity": round(float(rh_arr[i] if i < len(rh_arr) and rh_arr[i] is not None else 55.0), 0),
                    "temperature": round(float(t_arr[i] if i < len(t_arr) and t_arr[i] is not None else 24.0), 1),
                }
            )

        bundle = {
            "location": {"name": city_name, "lat": lat, "lon": lon},
            "source_mode": "Live Open-Meteo Telemetry",
            "current_pollutants": {
                "pm2_5": round(float(cur_aq.get("pm2_5") or 18.0), 1),
                "pm10": round(float(cur_aq.get("pm10") or 32.0), 1),
                "no2": round(float(cur_aq.get("nitrogen_dioxide") or 18.0), 1),
                "o3": round(float(cur_aq.get("ozone") or 42.0), 1),
                "so2": round(float(cur_aq.get("sulphur_dioxide") or 6.0), 1),
                "co": round(float(cur_aq.get("carbon_monoxide") or 260.0), 1),
            },
            "weather": {
                "temperature": round(float(cur_wx.get("temperature_2m") or 24.0), 1),
                "humidity": round(float(cur_wx.get("relative_humidity_2m") or 55.0), 0),
                "wind_speed": round(float(cur_wx.get("wind_speed_10m") or 10.0), 1),
                "uv_index": round(float(cur_aq.get("uv_index") or 3.5), 1),
            },
            "history_rows": history_rows,
            "future_weather": future_weather,
        }
        _CACHE[cache_key] = (now_ts, bundle)
        return bundle
    except Exception:
        return _synthetic_bundle(city_name, lat, lon)
