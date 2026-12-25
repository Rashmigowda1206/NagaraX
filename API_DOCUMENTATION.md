# REST & WebSocket API Documentation – TrafficIQ

Interactive OpenAPI documentation is served live at `/api/docs` and `/api/openapi.json`.

## Modular Endpoints
- `GET /api/health` — Database backend status, timezone, and imported counts.
- `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `GET /api/auth/roles`, `GET/POST/PATCH /api/auth/users`, `GET /api/auth/audit-logs` — JWT authentication, bcrypt hashing, 4-role RBAC, and audit logging.
- `GET /api/dashboard?mode=HISTORICAL|LIVE|SIMULATION` — Bengaluru Traffic Index, KPIs, corridors, trends, weather, and alarms.
- `GET /api/cities`, `GET /api/cities/locations?q=...` — Locked Bengaluru metadata and 23+ searchable OSM landmarks.
- `GET /api/map/search?q=...`, `GET /api/map/layers?mode=...` — Location search and GeoJSON layers (`road_network`, `monitoring_points`, `traffic_signals`, `intersections`, `accident_hotspots`, `traffic_violations`, `traffic_incidents`).
- `GET /api/roads`, `GET /api/roads/{road_id}` — OSM road catalog and detailed historical observations.
- `GET /api/traffic`, `GET /api/congestion`, `GET /api/peak-hours` — Density, congestion rankings with configurable thresholds, and temporal patterns.
- `GET /api/accidents`, `GET /api/hotspots`, `POST /api/hotspots/detect`, `GET /api/violations`, `GET /api/road-network` — Crash records, DBSCAN/KDE hotspots, area violations, NetworkX graph centrality.
- `GET /api/models`, `POST /api/models/train`, `POST /api/predictions`, `GET /api/predictions/history` — ML registry, retraining, and scenario inference.
- `GET /api/incidents`, `POST /api/incidents/{id}/acknowledge`, `POST /api/incidents/{id}/resolve` — Alert triage & historical incident workflow.
- `GET /api/datasets`, `POST /api/datasets/sync/{kaggle|osm|weather}`, `POST /api/datasets/preview`, `POST /api/datasets/upload`, `GET /api/data-sources` — Ingestion, profiling, mapping, and source health.
- `GET /api/reports/types`, `GET /api/reports/download?report_type=...&fmt=pdf|xlsx|csv`, `GET /api/reports/powerbi/{view_name}` — Report generation & Power BI views.
- `GET /api/settings`, `PUT /api/settings` — Thresholds, Bengaluru config, and TomTom API key configuration.
- `WS /ws/traffic?mode=SIMULATION` — WebSocket wave stream strictly for Simulation Mode.
