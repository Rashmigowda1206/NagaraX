# NagaraX – Bengaluru Smart Mobility Intelligence Platform

A full-stack geospatial traffic analytics, machine learning, and smart-mobility command web platform built specifically around **Bengaluru, Karnataka, India** (`12.9716, 77.5946`).

---

## Live Deployment & Repository Links

| Resource | Link |
| --- | --- |
| **Live Web Application (Production)** | **https://nagarax.vercel.app** |
| **Vercel Production Mirror** | https://nagarax-rashmigowda1206.vercel.app |
| **Interactive API Docs (FastAPI / Swagger)** | https://nagarax.vercel.app/api/docs |
| **Backend Health Endpoint** | https://nagarax.vercel.app/api/health |
| **GitHub Repository** | https://github.com/Rashmigowda1206/NagaraX |

---

## Project Screenshots (Live Production)

### 1. Command Centre Overview – Desktop (`1440×900`)
Clean **Modern Mobility Platform** light SaaS interface featuring Bengaluru KPIs, Bengaluru Traffic Index gauge, interactive OSM Bengaluru corridor map, trend analytics, and real-time alarm table.

![NagaraX Command Centre Overview Desktop](docs/screenshots/overview-desktop.png)

### 2. Bengaluru Traffic Map & Location Search (`MG Road` Verified)
OpenStreetMap vector road network (`1,100` links), `350` OSM traffic signal nodes, and Nominatim/OSM search navigation (verified `MG Road` at `12.9755, 77.6068`).

![NagaraX Bengaluru Traffic Map MG Road](docs/screenshots/bengaluru-map-mg-road.png)

### 3. Traffic Density & Weather Correlation Analytics
Road-level capacity utilization, area averages across `8,936` Kaggle Bengaluru records, and meteorological correlations from Open-Meteo.

![NagaraX Traffic Density Analytics](docs/screenshots/traffic-density-analytics.png)

### 4. Machine Learning Traffic Prediction
Chronologically split Regression, Classification, and Incident Proxy models serving confidence-bounded corridor forecasts (`POST /api/predictions`).

![NagaraX ML Traffic Prediction](docs/screenshots/ml-prediction-desktop.png)

### 5. Responsive Mobile Command Interface (`390×844`)
Adaptive two-row top bar, slide-over navigation drawer, stacked KPI cards, and zero horizontal overflow.

![NagaraX Mobile Responsive Overview](docs/screenshots/overview-mobile.png)

---

## Core Capabilities

- **Modern Mobility Platform UI**: Light SaaS palette (`#F5F7FA` background, `#FFFFFF` cards & sidebar, `#2563EB` primary accent, `#10B981` / `#0D9488` mint/teal accents, `Inter` typography) across 16 backend-connected pages.
- **Locked Bengaluru Geography**: Centered on `(12.9716, 77.5946)` with metropolitan bounds (`maxBounds`) and verified OpenStreetMap geometry for 23+ searchable Bengaluru landmarks (MG Road, Trinity Circle, Silk Board Junction, Electronic City, Whitefield, Hebbal, Koramangala, Indiranagar, Outer Ring Road, Kempegowda International Airport, etc.).
- **Three Distinct Operating Modes**:
  1. **HISTORICAL MODE**: Serves imported Kaggle Bengaluru records (`8,936` rows, `2022-01-01` to `2024-08-09`) with exact record counts and date ranges.
  2. **LIVE DATA MODE**: Uses live feeds where configured (Open-Meteo live Bengaluru weather active; TomTom Traffic Flow API explicitly reported `NOT_CONFIGURED` until `TOMTOM_API_KEY` is provided).
  3. **SIMULATION MODE**: Generates clearly labeled synthetic congestion waves over verified Bengaluru road corridors via WebSocket (`/ws/traffic` locally) or serverless HTTP polling (`/api/traffic/simulation-tick` on Vercel).
- **16 Connected Modules**: Command Centre Overview, Bengaluru Traffic Map, Traffic Density Analytics, Congestion Intelligence, Accident Hotspot Analysis, Peak-Hour Analytics, Traffic Violation Analytics, Road Network Intelligence, Traffic Prediction, Incident Management, Reports & Insights, Dataset Management, Data Source Management, Model Performance, System Settings, and User Management.
- **Machine Learning, Exports & Power BI**: Chronological 80/20 splits for Traffic Volume Regression, Congestion Classification, Incident Proxy Classification, and K-Means / DBSCAN Clustering; PDF, Excel (`.xlsx`), CSV downloads, and analytical Power BI SQL views.
- **Spatial Runtime**: SQLAlchemy + GeoAlchemy2 + Alembic schema supporting PostgreSQL/PostGIS (`GEOMETRY(..., 4326)`), plus an automatic SQLite + Shapely runtime for zero-config local and Vercel Serverless execution.

---

## Verified Data Sources & Benchmarks

- **Kaggle (`preethamgouda/banglore-city-traffic-dataset`)**: `8,936` cleaned records (`100.0%` quality score), `8` areas, `16` corridors (`data/raw/`, `data/cleaned/`, `data/analytical/`).
- **OpenStreetMap (Overpass & Nominatim)**: `1,100` roads, `1,100` segments, `287` major intersections, `350` traffic signal nodes, and `35` resolved locations.
- **Open-Meteo API**: `223` current & 2024 historical weather records for Bengaluru.
- **OpenCity (`data.opencity.in`)**: Programmatic access returned Cloudflare `HTTP 403` (`Cf-Mitigated: challenge`), accurately surfaced as `BLOCKED` with full manual CSV/Excel/GeoJSON/KML/PDF upload, column profiling, and schema mapping UI.
- **TomTom Traffic API**: `NOT_CONFIGURED` cleanly until an API key is supplied.

---

## Documentation Index

- [ARCHITECTURE.md](ARCHITECTURE.md)
- [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md)
- [DATA_DICTIONARY.md](DATA_DICTIONARY.md)
- [DATASET_SOURCES.md](DATASET_SOURCES.md)
- [DATA_INGESTION.md](DATA_INGESTION.md)
- [GEOSPATIAL_METHODOLOGY.md](GEOSPATIAL_METHODOLOGY.md)
- [ML_METHODOLOGY.md](ML_METHODOLOGY.md)
- [API_DOCUMENTATION.md](API_DOCUMENTATION.md)
- [POWER_BI_GUIDE.md](POWER_BI_GUIDE.md)
- [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)
- [TESTING_REPORT.md](TESTING_REPORT.md)
- [PROJECT_SHOWCASE.md](PROJECT_SHOWCASE.md)

---

## Quick Startup & Deployment

### Option 1: Production Deployment (Vercel Services)
Configured via [vercel.json](vercel.json) (`frontend` Vite SPA + `backend` FastAPI ASGI service routing `/api/*`) with runtime seed synchronization into `/tmp/nagarax_data` and cross-version ML recovery.

### Option 2: Docker Compose (PostgreSQL + PostGIS + Redis + FastAPI + Nginx)
```powershell
docker compose up --build -d
```

### Option 3: Local Development (Windows / Python 3.13 + Node)
See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) or run:
```powershell
# Backend API on http://127.0.0.1:8000
python -u backend\run_local.py server

# Frontend dev server on http://localhost:5173
Set-Location frontend; npm run dev
```
