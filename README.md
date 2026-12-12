# AirAware — Smart Air Quality Monitor, Predictor & Health Companion

AirAware is a full-stack **Web, Progressive Web App (PWA), and React Native Mobile** application built to help people **understand**, **monitor**, and **predict** air pollution and its health impacts.

## Key Capabilities

1. **Real-Time Monitoring**: Live pollutant telemetry (`PM2.5`, `PM10`, `NO₂`, `O₃`, `SO₂`, `CO`) and weather dispersion (`Temperature`, `Humidity`, `Wind Speed`, `UV Index`) via Open-Meteo APIs with an automatic physics-based offline simulation fallback.
2. **Pollution Source Attribution**: Estimates probable contributing drivers (Vehicular Traffic, Road Dust & Construction, Industrial & Combustion, Photochemical Smog, Weather Stagnation).
3. **ML Air Quality Forecasting (24h / 72h)**: Pure-Python Ridge Regression + Diurnal Fourier Harmonics + Meteorological Dispersion model predicting hourly AQI, 90% confidence intervals, best outdoor window, and peak pollution risk.
4. **Interactive "What-If" Simulator**: Test how reducing traffic, cutting industrial output, increasing urban green cover, or changing wind speed alters AQI and safe outdoor minutes.
5. **Understand Hub**: Interactive US EPA AQI scale explorer, microscopic particle size comparison (`70 µm` Hair vs `10 µm` PM10 vs `2.5 µm` PM2.5), weather physics, and WHO pollutant guidelines.
6. **Personalized Health & Exposure Diary**: Risk profiles (`General Adult`, `Child/Senior`, `Asthma/Respiratory`, `Cardiovascular Risk`, `Outdoor Athlete`), 24h cigarette-equivalent PM2.5 dose, mask guidance, and SQLite symptom tracking.
7. **Community Sensing & Alerts**: Configurable AQI alert thresholds, browser push alerts, saved city benchmarking, and crowdsourced neighborhood pollution reports.

## Project Structure

- `backend/` — Zero-dependency Python 3 REST API, EPA AQI engine, Ridge-Fourier ML predictor, Open-Meteo client, and SQLite persistence.
- `frontend/` — Responsive Web Dashboard + Installable Mobile PWA (`manifest.webmanifest`, `sw.js`, bottom mobile navigation, and desktop Mobile Preview toggle).
- `mobile/` — React Native (Expo) native iOS/Android companion app consuming the same backend API.
- `tests/` — Automated unit & API integration tests.

## Quick Start (Web & Mobile PWA)

```powershell
python backend/server.py --port 8080
```

Open `http://127.0.0.1:8080` in any desktop or mobile browser (or click **Mobile View** in the top bar on desktop to preview the mobile app experience).

## Running Automated Tests

```powershell
python -m unittest discover -s tests -v
```
