"""US EPA AQI computation, pollution source attribution, and personalized health risk engine."""

from __future__ import annotations

from typing import Any

# US EPA AQI Breakpoints: (C_low, C_high, I_low, I_high)
# Units: PM2.5 (ug/m3), PM10 (ug/m3), O3 (ppb), NO2 (ppb), SO2 (ppb), CO (ppm)
EPA_BREAKPOINTS: dict[str, list[tuple[float, float, int, int]]] = {
    "pm2_5": [
        (0.0, 9.0, 0, 50),
        (9.1, 35.4, 51, 100),
        (35.5, 55.4, 101, 150),
        (55.5, 125.4, 151, 200),
        (125.5, 225.4, 201, 300),
        (225.5, 500.4, 301, 500),
    ],
    "pm10": [
        (0.0, 54.0, 0, 50),
        (55.0, 154.0, 51, 100),
        (155.0, 254.0, 101, 150),
        (255.0, 354.0, 151, 200),
        (355.0, 424.0, 201, 300),
        (425.0, 604.0, 301, 500),
    ],
    "o3": [
        (0.0, 54.0, 0, 50),
        (55.0, 70.0, 51, 100),
        (71.0, 85.0, 101, 150),
        (86.0, 105.0, 151, 200),
        (106.0, 200.0, 201, 300),
        (201.0, 404.0, 301, 500),
    ],
    "no2": [
        (0.0, 53.0, 0, 50),
        (54.0, 100.0, 51, 100),
        (101.0, 360.0, 101, 150),
        (361.0, 649.0, 151, 200),
        (650.0, 1249.0, 201, 300),
        (1250.0, 2049.0, 301, 500),
    ],
    "so2": [
        (0.0, 35.0, 0, 50),
        (36.0, 75.0, 51, 100),
        (76.0, 185.0, 101, 150),
        (186.0, 304.0, 151, 200),
        (305.0, 604.0, 201, 300),
        (605.0, 1004.0, 301, 500),
    ],
    "co": [
        (0.0, 4.4, 0, 50),
        (4.5, 9.4, 51, 100),
        (9.5, 12.4, 101, 150),
        (12.5, 15.4, 151, 200),
        (15.5, 30.4, 201, 300),
        (30.5, 50.4, 301, 500),
    ],
}

AQI_CATEGORIES: list[dict[str, Any]] = [
    {
        "max_aqi": 50,
        "level": "Good",
        "color": "#10b981",
        "bg": "rgba(16, 185, 129, 0.14)",
        "summary": "Clean air with minimal health risk for everyone.",
    },
    {
        "max_aqi": 100,
        "level": "Moderate",
        "color": "#eab308",
        "bg": "rgba(234, 179, 8, 0.15)",
        "summary": "Acceptable air quality; unusually sensitive individuals should pace exertion.",
    },
    {
        "max_aqi": 150,
        "level": "Unhealthy for Sensitive Groups",
        "color": "#f97316",
        "bg": "rgba(249, 115, 22, 0.16)",
        "summary": "Children, older adults, and people with asthma or heart disease face higher risk.",
    },
    {
        "max_aqi": 200,
        "level": "Unhealthy",
        "color": "#ef4444",
        "bg": "rgba(239, 68, 68, 0.16)",
        "summary": "Everyone may begin experiencing respiratory irritation; limit prolonged outdoor effort.",
    },
    {
        "max_aqi": 300,
        "level": "Very Unhealthy",
        "color": "#a855f7",
        "bg": "rgba(168, 85, 247, 0.16)",
        "summary": "Health alert: significant respiratory and cardiovascular risk across all groups.",
    },
    {
        "max_aqi": 9999,
        "level": "Hazardous",
        "color": "#be123c",
        "bg": "rgba(190, 18, 60, 0.18)",
        "summary": "Emergency conditions: avoid outdoor exposure and run indoor HEPA filtration.",
    },
]

POLLUTANT_META: dict[str, dict[str, str]] = {
    "pm2_5": {
        "name": "PM2.5",
        "full_name": "Fine Particulate Matter",
        "unit": "µg/m³",
        "who_guideline": "15 µg/m³ (24h)",
        "origin": "Vehicle exhaust, biomass burning, industrial combustion, secondary aerosols.",
        "impact": "Penetrates deep into alveoli and enters the bloodstream, raising cardiovascular and asthma risk.",
    },
    "pm10": {
        "name": "PM10",
        "full_name": "Coarse Particulate Matter",
        "unit": "µg/m³",
        "who_guideline": "45 µg/m³ (24h)",
        "origin": "Road dust resuspension, construction sites, pollen, and crustal soil.",
        "impact": "Irritates eyes, nose, throat, and upper airways; triggers coughing and wheezing.",
    },
    "no2": {
        "name": "NO₂",
        "full_name": "Nitrogen Dioxide",
        "unit": "µg/m³",
        "who_guideline": "25 µg/m³ (24h)",
        "origin": "Diesel & petrol engines, power plants, urban traffic corridors.",
        "impact": "Inflames airway lining, reduces lung immunity, and worsens pediatric asthma.",
    },
    "o3": {
        "name": "O₃",
        "full_name": "Ground-Level Ozone",
        "unit": "µg/m³",
        "who_guideline": "100 µg/m³ (8h)",
        "origin": "Formed by sunlight reacting with NOx and volatile organic compounds (VOCs).",
        "impact": "Causes chest tightness, throat irritation, and reduced lung capacity during afternoon peaks.",
    },
    "so2": {
        "name": "SO₂",
        "full_name": "Sulfur Dioxide",
        "unit": "µg/m³",
        "who_guideline": "40 µg/m³ (24h)",
        "origin": "Coal/oil combustion, refineries, brick kilns, and shipping fuels.",
        "impact": "Rapidly constricts bronchial tubes, especially dangerous for people with asthma.",
    },
    "co": {
        "name": "CO",
        "full_name": "Carbon Monoxide",
        "unit": "µg/m³",
        "who_guideline": "4000 µg/m³ (24h)",
        "origin": "Incomplete fuel combustion in congested traffic, generators, and stoves.",
        "impact": "Binds to hemoglobin, lowering oxygen delivery to heart and brain tissues.",
    },
}

HEALTH_PROFILES: dict[str, dict[str, Any]] = {
    "general": {
        "label": "General Adult",
        "sensitivity": 1.0,
        "description": "Healthy adult with no chronic respiratory or cardiac conditions.",
    },
    "child_elderly": {
        "label": "Child / Senior (65+)",
        "sensitivity": 1.35,
        "description": "Developing or aging lungs requiring stricter exposure limits.",
    },
    "asthma": {
        "label": "Asthma / Respiratory",
        "sensitivity": 1.6,
        "description": "Airways react strongly to PM2.5, O₃, and SO₂ spikes.",
    },
    "cardiac": {
        "label": "Cardiovascular Risk",
        "sensitivity": 1.5,
        "description": "Sensitive to fine particulates (PM2.5) and carbon monoxide.",
    },
    "athlete": {
        "label": "Outdoor Athlete",
        "sensitivity": 1.4,
        "description": "High minute-ventilation increases total inhaled pollutant dose by 3–5×.",
    },
}


def _ugm3_to_epa_unit(pollutant: str, value_ugm3: float) -> float:
    """Convert Open-Meteo µg/m³ measurements into US EPA breakpoint units."""
    v = max(0.0, float(value_ugm3))
    if pollutant in ("pm2_5", "pm10"):
        return round(v, 1)
    if pollutant == "o3":
        return round(v * 0.509, 0)  # ppb at 25C, 1 atm
    if pollutant == "no2":
        return round(v * 0.532, 0)  # ppb
    if pollutant == "so2":
        return round(v * 0.382, 0)  # ppb
    if pollutant == "co":
        return round((v / 1000.0) * 0.873, 1)  # ppm
    return v


def compute_sub_aqi(pollutant: str, value_ugm3: float) -> int:
    """Compute US EPA sub-index AQI for a single pollutant from µg/m³."""
    if pollutant not in EPA_BREAKPOINTS:
        return 0
    conc = _ugm3_to_epa_unit(pollutant, value_ugm3)
    table = EPA_BREAKPOINTS[pollutant]
    for c_low, c_high, i_low, i_high in table:
        if conc <= c_high:
            conc_clamped = max(c_low, conc)
            aqi = ((i_high - i_low) / (c_high - c_low)) * (conc_clamped - c_low) + i_low
            return int(round(aqi))
    return 500


def get_category(aqi: int) -> dict[str, Any]:
    """Return category styling and summary for a numeric AQI value."""
    for cat in AQI_CATEGORIES:
        if aqi <= cat["max_aqi"]:
            return cat
    return AQI_CATEGORIES[-1]


def compute_overall_aqi(pollutants: dict[str, float]) -> dict[str, Any]:
    """Compute overall AQI, sub-indices, category, and dominant pollutant."""
    sub_indices: dict[str, int] = {}
    for key in ("pm2_5", "pm10", "no2", "o3", "so2", "co"):
        val = float(pollutants.get(key, 0.0) or 0.0)
        sub_indices[key] = compute_sub_aqi(key, val)

    dominant = max(sub_indices, key=lambda k: sub_indices[k])
    overall = sub_indices[dominant]
    category = get_category(overall)
    return {
        "aqi": overall,
        "dominant_pollutant": dominant,
        "dominant_label": POLLUTANT_META[dominant]["name"],
        "sub_indices": sub_indices,
        "category": category,
    }


def estimate_pollution_sources(
    pollutants: dict[str, float], weather: dict[str, float]
) -> list[dict[str, Any]]:
    """Estimate probable local pollution drivers using chemical & weather signatures."""
    pm25 = max(0.1, float(pollutants.get("pm2_5", 10.0)))
    pm10 = max(pm25, float(pollutants.get("pm10", 20.0)))
    no2 = max(0.0, float(pollutants.get("no2", 15.0)))
    so2 = max(0.0, float(pollutants.get("so2", 5.0)))
    o3 = max(0.0, float(pollutants.get("o3", 40.0)))
    co = max(0.0, float(pollutants.get("co", 250.0)))

    wind = max(0.5, float(weather.get("wind_speed", 10.0)))
    temp = float(weather.get("temperature", 25.0))
    humidity = float(weather.get("humidity", 55.0))

    coarse_dust = max(0.0, pm10 - pm25)

    # Heuristic physics/chemistry-informed scoring
    traffic_score = no2 * 1.35 + (co / 25.0) * 0.8 + pm25 * 0.35
    dust_score = coarse_dust * 1.15 + (max(0.0, 50.0 - humidity) * 0.3)
    industrial_score = so2 * 2.1 + pm25 * 0.45 + no2 * 0.25
    photochem_score = max(0.0, o3 - 35.0) * 0.85 + max(0.0, temp - 24.0) * 1.1
    stagnation_score = max(0.0, (16.0 - wind) * 2.4) + max(0.0, humidity - 65.0) * 0.4

    raw = [
        ("Vehicular Traffic", traffic_score, "#38bdf8", "NO₂ & CO exhaust signature from road transport"),
        ("Road Dust & Construction", dust_score, "#f59e0b", "Coarse PM10-to-PM2.5 particle ratio"),
        ("Industrial & Combustion", industrial_score, "#f43f5e", "SO₂ & fine combustion aerosols"),
        ("Photochemical Smog (O₃)", photochem_score, "#a855f7", "Sunlight-driven ozone formation"),
        ("Weather Trap / Stagnation", stagnation_score, "#64748b", "Low wind dispersion & boundary-layer trapping"),
    ]
    total = sum(max(1.0, item[1]) for item in raw)

    results = []
    for name, score, color, driver in raw:
        pct = round((max(1.0, score) / total) * 100)
        results.append(
            {
                "source": name,
                "share_pct": pct,
                "color": color,
                "evidence": driver,
            }
        )

    # Normalize rounding to sum cleanly to 100
    diff = 100 - sum(r["share_pct"] for r in results)
    results.sort(key=lambda r: r["share_pct"], reverse=True)
    if results:
        results[0]["share_pct"] += diff
    return results


def assess_health_risk(
    aqi_info: dict[str, Any],
    pollutants: dict[str, float],
    profile_key: str = "general",
) -> dict[str, Any]:
    """Generate personalized health risk, exposure window, and protective guidance."""
    profile = HEALTH_PROFILES.get(profile_key, HEALTH_PROFILES["general"])
    sensitivity = float(profile["sensitivity"])
    aqi = int(aqi_info["aqi"])
    pm25 = float(pollutants.get("pm2_5", 10.0))

    effective_aqi = aqi * sensitivity
    risk_score = min(100, int(round((effective_aqi / 260.0) * 100)))

    # Berkeley Earth rule of thumb: ~22 ug/m3 PM2.5 over 24h ≈ 1 cigarette
    cigs_per_day = round(pm25 / 22.0, 2)

    if effective_aqi <= 55:
        risk_tier = "Low"
        safe_minutes = 240
        mask = "None needed"
        exercise = "Great conditions for outdoor runs, cycling, and open-window ventilation."
        indoor = "Natural cross-ventilation recommended."
    elif effective_aqi <= 110:
        risk_tier = "Mild"
        safe_minutes = 120
        mask = "Optional surgical/cloth mask near busy roads"
        exercise = "Normal outdoor activity OK; choose parks over roadside routes."
        indoor = "Open windows during mid-afternoon when wind dispersion peaks."
    elif effective_aqi <= 170:
        risk_tier = "Elevated"
        safe_minutes = 55
        mask = "KF94 or N95 recommended outdoors"
        exercise = "Shorten vigorous outdoor workouts; move intense cardio indoors."
        indoor = "Keep roadside windows closed; run air purifier if available."
    elif effective_aqi <= 250:
        risk_tier = "High"
        safe_minutes = 25
        mask = "Well-fitted N95 / FFP2 respirator advised"
        exercise = "Avoid strenuous outdoor exertion; switch to indoor workouts."
        indoor = "Seal drafts, avoid incense/candles, and run HEPA filtration on medium-high."
    else:
        risk_tier = "Severe"
        safe_minutes = 10
        mask = "Strict N95/N99 seal required for essential outdoor trips"
        exercise = "Cancel outdoor exercise and keep sensitive individuals indoors."
        indoor = "Maintain clean-air room with continuous HEPA filtration."

    checklist = [
        f"Limit continuous outdoor exertion to ~{safe_minutes} min",
        f"Mask guidance: {mask}",
        indoor,
    ]
    if profile_key == "asthma":
        checklist.append("Keep rescue bronchodilator inhaler accessible before stepping out.")
    elif profile_key == "cardiac":
        checklist.append("Monitor resting pulse and avoid steep climbs in polluted corridors.")
    elif profile_key == "athlete":
        checklist.append("Schedule training during lowest-AQI window (see 24h forecast).")

    return {
        "profile_key": profile_key if profile_key in HEALTH_PROFILES else "general",
        "profile_label": profile["label"],
        "risk_tier": risk_tier,
        "risk_score": risk_score,
        "safe_outdoor_minutes": safe_minutes,
        "cigarette_equivalent_24h": cigs_per_day,
        "mask_recommendation": mask,
        "exercise_advice": exercise,
        "indoor_advice": indoor,
        "action_checklist": checklist,
    }
