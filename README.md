# TRAFFICIQ (NagaraX) – Bengaluru Smart City Traffic Intelligence & Command Operation Center

A full-stack geospatial traffic analytics, machine learning, and smart-city command-center web platform specifically built around **Bengaluru, Karnataka, India** (`12.9716, 77.5946`).

## Core Capabilities
- **Smart City Command Center UI**: Dark-blue operational theme (`#080D1C`, `#111A35`, `#347FFF`, `#38D8F2`), centered beveled header, left Bengaluru Traffic Index & trend panel, 70–80% interactive Bengaluru MapLibre GL JS workspace, right dynamic map legend & selected-object inspector, and bottom Real-Time Alarm Display.
- **Locked Bengaluru Geography**: Centered on `(12.9716, 77.5946)` with metropolitan bounds (`maxBounds`) and real OpenStreetMap road networks, intersections, traffic signals, and 23+ searchable verified Bengaluru locations (MG Road, Silk Board Junction, Electronic City, Whitefield, Hebbal, Koramangala, Indiranagar, Outer Ring Road, Kempegowda International Airport, etc.).
- **Three Distinct Operating Modes**:
  1. **HISTORICAL MODE**: Serves verified imported historical datasets with exact record counts and date ranges.
  2. **LIVE DATA MODE**: Uses genuine configured live feeds (Open-Meteo live weather active; TomTom Traffic Flow API when `TOMTOM_API_KEY` is configured, explicitly marked `NOT_CONFIGURED` otherwise).
  3. **SIMULATION MODE**: Streams clearly labeled synthetic demonstration congestion waves over verified Bengaluru road corridors via WebSocket (`/ws/traffic`).
- **16 Connected Pages**: Command Centre Overview, Bengaluru Traffic Map, Traffic Density Analytics, Congestion Intelligence, Accident Hotspot Analysis, Peak-Hour Analytics, Traffic Violation Analytics, Road Network Intelligence, Traffic Prediction, Incident Management, Reports & Insights, Dataset Management, Data Source Management, Model Performance, System Settings, and User Management.
- **PostgreSQL + PostGIS & Local Spatial Runtime**: Full SQLAlchemy + GeoAlchemy2 + Alembic schema with PostGIS `GEOMETRY(..., 4326)` support, Power BI analytical SQL views, and a local SQLite + Shapely spatial runtime when running without Docker/PostgreSQL.
- **Machine Learning & Reporting**: Chronologically split Regression (Volume), Classification (Congestion & Incident Risk Proxy), and Clustering (K-Means + DBSCAN) persisted via Joblib; PDF, Excel (`.xlsx`), CSV, and Power BI exports.

## Quick Local Startup
See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for local and Docker Compose startup instructions.
