# System Architecture – TrafficIQ (NagaraX)

## Overview
TrafficIQ follows a decoupled three-tier web architecture built specifically for Bengaluru urban mobility intelligence:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                React 19 + TypeScript + Vite + MapLibre GL JS            │
│  16 Command Center Views | Mode Switcher (Historical/Live/Simulation)   │
│  Recharts Telemetry | Search & Layer Controls | RBAC Auth Modal         │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ REST (/api/*) & WebSocket (/ws/traffic)
┌───────────────────────────────▼─────────────────────────────────────────┐
│                      FastAPI Backend (Python 3.13)                      │
│  20 Modular Routers | JWT + bcrypt RBAC | Pydantic v2 | Audit Logs      │
│  Ingestion (Kaggle, OSM Overpass/Nominatim, Open-Meteo, CSV/KML/PDF)    │
│  Analytics (Density, Congestion, DBSCAN/KDE Hotspots, NetworkX)         │
│  ML Engine (Linear/RF/GBM/XGBoost/KMeans/DBSCAN + Joblib Registry)      │
│  Reports (ReportLab PDF + Matplotlib Charts, OpenPyXL Excel, CSV)       │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ SQLAlchemy 2.0 + GeoAlchemy2 / Shapely
┌───────────────────────────────▼─────────────────────────────────────────┐
│   PostgreSQL 16 + PostGIS 3.4 (Docker/Prod)  OR  SQLite Local Runtime   │
│   24 Normalized Spatial & Analytical Tables + 7 Power BI SQL Views      │
│   Separate Storage Tiers: data/raw -> data/cleaned -> data/analytical   │
└─────────────────────────────────────────────────────────────────────────┘
```

## Key Architectural Guarantees
1. **City Lock & Real Coordinates**: City defaults are locked to Bengaluru (`12.9716, 77.5946`). Coordinates are resolved via OpenStreetMap Nominatim/Overpass and validated against metropolitan bounds.
2. **Data Provenance & Separation**: Raw, cleaned, and analytical artifacts are stored separately on disk (`data/raw`, `data/cleaned`, `data/analytical`) with transformation logs and quality scores in `dataset_import_history`.
3. **No Fabricated Live Data**: Historical records are labeled `HISTORICAL`; blocked sources (`data.opencity.in` Cloudflare 403) are marked `BLOCKED`; unconfigured keys (`TOMTOM_API_KEY`) are marked `NOT_CONFIGURED`; synthetic demos run solely in `SIMULATION` mode.
