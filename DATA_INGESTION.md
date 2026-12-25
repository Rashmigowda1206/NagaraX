# Data Ingestion & Quality Pipeline – TrafficIQ

## Three-Tier Storage Architecture
1. `data/raw/` — Immutable raw files as downloaded from Kaggle, OSM Overpass/Nominatim, Open-Meteo, or uploaded by administrators.
2. `data/cleaned/` — Deduplicated, date-standardized, type-cast, domain-validated CSVs plus quarantined invalid rows (`*_rejected.csv`).
3. `data/analytical/` — Feature-enriched analytical tables with congestion classifications and density scores.

## Ingestion Workflow Steps
1. **Source Inspection**: Detects file format (`.csv`, `.xlsx`, `.geojson`, `.kml`, `.pdf`), columns, data types, row counts, missing values, duplicates, and out-of-bounds coordinates outside Bengaluru (`12.73..13.24`, `77.38..77.88`).
2. **Schema Mapping**: Built-in normalization (`M.G. Road` -> `MG Road`) plus interactive UI column mapping for custom OpenCity/BTP uploads.
3. **Quarantine Without Silent Drops**: Records failing domain bounds (e.g., speed <= 0 or > 140 km/h, invalid coordinates) are logged and exported to `data/cleaned/*_rejected.csv` and counted in `dataset_import_history`.
4. **Data Quality Score**: Calculated as `100 - missing_rate - duplicate_penalty - rejection_rate` and persisted per import run.
5. **Honest Precision Tracking**: Uploaded accident records record `coordinate_precision` (`EXACT_SOURCE`, `AREA_CENTROID`, or `NO_COORDS`); area-level violations record `AREA_LEVEL` without inventing street-level coordinates.
