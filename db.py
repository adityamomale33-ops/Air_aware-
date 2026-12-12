"""SQLite persistence for user profiles, saved cities, health logs, and community air reports."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from typing import Any

DB_PATH = os.path.join(os.path.dirname(__file__), "airaware.db")


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create tables and seed default locations/reports if empty."""
    with _get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS user_preferences (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                health_profile TEXT NOT NULL DEFAULT 'general',
                alert_threshold INTEGER NOT NULL DEFAULT 100,
                default_city TEXT NOT NULL DEFAULT 'Pune',
                default_lat REAL NOT NULL DEFAULT 18.5204,
                default_lon REAL NOT NULL DEFAULT 73.8567
            );

            CREATE TABLE IF NOT EXISTS saved_locations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                country TEXT NOT NULL DEFAULT '',
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS health_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                city TEXT NOT NULL,
                aqi INTEGER NOT NULL,
                exposure_minutes INTEGER NOT NULL DEFAULT 30,
                symptoms TEXT NOT NULL DEFAULT 'None',
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS community_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                city TEXT NOT NULL,
                area TEXT NOT NULL,
                category TEXT NOT NULL,
                severity TEXT NOT NULL,
                description TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )

        cur = conn.execute("SELECT COUNT(*) FROM user_preferences")
        if cur.fetchone()[0] == 0:
            conn.execute(
                """
                INSERT INTO user_preferences (id, health_profile, alert_threshold, default_city, default_lat, default_lon)
                VALUES (1, 'general', 100, 'Pune', 18.5204, 73.8567)
                """
            )

        cur = conn.execute("SELECT COUNT(*) FROM saved_locations")
        if cur.fetchone()[0] == 0:
            now = datetime.now().isoformat(timespec="minutes")
            defaults = [
                ("Pune", "India", 18.5204, 73.8567, now),
                ("Mumbai", "India", 19.0760, 72.8777, now),
                ("New Delhi", "India", 28.6139, 77.2090, now),
                ("London", "United Kingdom", 51.5072, -0.1276, now),
            ]
            conn.executemany(
                "INSERT INTO saved_locations (name, country, lat, lon, created_at) VALUES (?, ?, ?, ?, ?)",
                defaults,
            )

        cur = conn.execute("SELECT COUNT(*) FROM community_reports")
        if cur.fetchone()[0] == 0:
            now = datetime.now().isoformat(timespec="minutes")
            seeds = [
                ("Pune", "Shivajinagar Junction", "Traffic Exhaust", "Moderate", "Heavy evening congestion increasing NO₂ near bus corridor.", now),
                ("Pune", "Hinjewadi Phase 2", "Construction Dust", "High", "Active road excavation kicking up visible PM10 dust plumes.", now),
                ("New Delhi", "Anand Vihar", "Smog & Haze", "Severe", "Low wind inversion trapping dense morning haze.", now),
            ]
            conn.executemany(
                "INSERT INTO community_reports (city, area, category, severity, description, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                seeds,
            )


def get_preferences() -> dict[str, Any]:
    with _get_conn() as conn:
        row = conn.execute("SELECT * FROM user_preferences WHERE id = 1").fetchone()
        return dict(row) if row else {}


def update_preferences(data: dict[str, Any]) -> dict[str, Any]:
    current = get_preferences()
    health_profile = str(data.get("health_profile", current.get("health_profile", "general")))
    alert_threshold = int(data.get("alert_threshold", current.get("alert_threshold", 100)))
    default_city = str(data.get("default_city", current.get("default_city", "Pune")))
    default_lat = float(data.get("default_lat", current.get("default_lat", 18.5204)))
    default_lon = float(data.get("default_lon", current.get("default_lon", 73.8567)))

    with _get_conn() as conn:
        conn.execute(
            """
            UPDATE user_preferences
            SET health_profile = ?, alert_threshold = ?, default_city = ?, default_lat = ?, default_lon = ?
            WHERE id = 1
            """,
            (health_profile, alert_threshold, default_city, default_lat, default_lon),
        )
    return get_preferences()


def list_locations() -> list[dict[str, Any]]:
    with _get_conn() as conn:
        rows = conn.execute("SELECT * FROM saved_locations ORDER BY id ASC").fetchall()
        return [dict(r) for r in rows]


def add_location(name: str, country: str, lat: float, lon: float) -> list[dict[str, Any]]:
    with _get_conn() as conn:
        existing = conn.execute(
            "SELECT id FROM saved_locations WHERE LOWER(name) = LOWER(?)", (name,)
        ).fetchone()
        if not existing:
            conn.execute(
                "INSERT INTO saved_locations (name, country, lat, lon, created_at) VALUES (?, ?, ?, ?, ?)",
                (name, country, lat, lon, datetime.now().isoformat(timespec="minutes")),
            )
    return list_locations()


def delete_location(loc_id: int) -> list[dict[str, Any]]:
    with _get_conn() as conn:
        conn.execute("DELETE FROM saved_locations WHERE id = ?", (loc_id,))
    return list_locations()


def list_health_logs() -> list[dict[str, Any]]:
    with _get_conn() as conn:
        rows = conn.execute("SELECT * FROM health_logs ORDER BY id DESC LIMIT 25").fetchall()
        return [dict(r) for r in rows]


def add_health_log(city: str, aqi: int, exposure_minutes: int, symptoms: str, notes: str) -> list[dict[str, Any]]:
    with _get_conn() as conn:
        conn.execute(
            "INSERT INTO health_logs (city, aqi, exposure_minutes, symptoms, notes, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (city, int(aqi), int(exposure_minutes), symptoms, notes, datetime.now().isoformat(timespec="minutes")),
        )
    return list_health_logs()


def list_reports(city: str | None = None) -> list[dict[str, Any]]:
    with _get_conn() as conn:
        if city:
            rows = conn.execute(
                "SELECT * FROM community_reports WHERE LOWER(city) = LOWER(?) ORDER BY id DESC LIMIT 30",
                (city,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM community_reports ORDER BY id DESC LIMIT 30").fetchall()
        return [dict(r) for r in rows]


def add_report(city: str, area: str, category: str, severity: str, description: str) -> list[dict[str, Any]]:
    with _get_conn() as conn:
        conn.execute(
            "INSERT INTO community_reports (city, area, category, severity, description, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (city, area, category, severity, description, datetime.now().isoformat(timespec="minutes")),
        )
    return list_reports()
