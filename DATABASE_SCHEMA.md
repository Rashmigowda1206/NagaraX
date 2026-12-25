# Database Schema & PostGIS Spatial Design – TrafficIQ

TrafficIQ defines 24 relational & spatial tables in `backend/app/db/models.py` plus 7 analytical SQL views in `backend/app/db/powerbi_views.py`.

## Dual-Dialect Spatial Architecture
- **Production / Docker (`DATABASE_URL=postgresql+psycopg://...`)**: Uses native **PostGIS** `GEOMETRY(POINT/LINESTRING/POLYGON, 4326)` columns via `GeoAlchemy2` (`backend/app/db/types.py`).
- **Local Development Runtime (SQLite + Shapely)**: Stores WKT geometries alongside explicit `lat`/`lon` float columns so all ingestion, analytics, and geospatial queries execute cleanly when PostgreSQL/Docker is not running locally.

## Core Tables (24)
1. `roles` — RBAC role definitions (`ADMINISTRATOR`, `TRAFFIC MANAGER`, `DATA ANALYST`, `OPERATIONS STAFF`)
2. `users` — User accounts with `bcrypt` password hashes, active flag, and role FK
3. `cities` — City lock configuration (Bengaluru, `12.9716, 77.5946`, bounding polygon)
4. `areas` — Verified Bengaluru localities, hubs, and 23+ required searchable landmarks (Nominatim verified)
5. `roads` — Real OpenStreetMap road ways with `highway_class`, `length_km`, `lanes`, `maxspeed_kph`, `degree_centrality`, `betweenness_centrality`, GeoJSON coords, and `LineString` geometry
6. `road_segments` — Granular OSM segments linked to `roads`
7. `intersections` — NetworkX graph nodes (`degree >= 3` or multi-road intersections) with centrality scores
8. `traffic_signals` — Verified OpenStreetMap `highway=traffic_signals` nodes (or uploaded BTP signal attributes)
9. `traffic_observations` — Cleaned & standardized road-level observations (volume, speed, TTI, congestion, capacity, incidents, weather, roadwork)
10. `traffic_volume` — Normalized volume & traffic density records
11. `congestion_records` — Categorized congestion records (`GREEN`/`YELLOW`/`ORANGE`/`RED`)
12. `accident_records` — Uploaded historical road crash records with explicit `coordinate_precision`
13. `accident_hotspots` — Computed DBSCAN / Spatial Grid / KDE hotspots with `classification_label` and `exposure_adjusted_risk`
14. `traffic_violations` — Area-level violation records (`geographic_precision=AREA_LEVEL`)
15. `weather_observations` — Open-Meteo live & historical weather records (`temperature_c`, `precipitation_mm`, `wind_speed_kmh`, WMO code)
16. `datasets` — Central dataset registry tracking format, publisher, record counts, period, license, quality score, and RAW/CLEANED/ANALYTICAL paths
17. `dataset_import_history` — Audit trail of every ingestion run, missing/duplicate/invalid coordinate counts, and transformation steps
18. `model_registry` — Trained ML model metadata, algorithm, version, Joblib artifact path, chronological train/test row counts
19. `model_metrics` — Evaluation metrics (`MAE`, `RMSE`, `R2`, `Accuracy`, `Precision`, `Recall`, `F1_Score`, `ROC_AUC`, `Silhouette_Score`, confusion matrices)
20. `prediction_results` — Logged prediction outputs and confidence intervals
21. `traffic_incidents` — Operational & historical alarm events with `is_historical` and `data_mode` flags
22. `audit_logs` — Security audit trail for logins, user changes, settings updates, uploads, and model retraining
23. `application_settings` — Configurable congestion thresholds, alert rules, city lock, and integration config
24. `data_source_configurations` — Live status (`CONNECTED`, `BLOCKED`, `NOT_CONFIGURED`, `READY`) for all 10 external & upload sources
