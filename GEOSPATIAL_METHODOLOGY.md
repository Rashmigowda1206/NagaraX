# Geospatial Methodology – TrafficIQ (Bengaluru)

## Coordinate Reference System & Geographic Lock
- **CRS**: EPSG:4326 (WGS 84) for API GeoJSON, PostGIS `GEOMETRY(..., 4326)`, and MapLibre GL JS rendering.
- **Default Center**: `12.9716° N, 77.5946° E` (Bengaluru, Karnataka, India), initial zoom `11.2`.
- **Metropolitan Bounding Box (`maxBounds`)**: `[77.32, 12.70]` to `[77.90, 13.26]`. All ingested coordinates outside metropolitan bounds are rejected/flagged and never silently shifted.

## Verified OpenStreetMap Integration
- **Locations & Landmarks (`areas`)**: Resolved programmatically from OpenStreetMap Nominatim (`nominatim.openstreetmap.org`) with `osm_place_id` and `display_name` metadata across 23+ required Bengaluru landmarks (MG Road, Trinity Circle, Brigade Road, Cubbon Park, Majestic, KR Market, Silk Board Junction, Electronic City, Koramangala, HSR Layout, Indiranagar, Whitefield, Marathahalli, Bellandur, Outer Ring Road, Hebbal, Yeshwanthpur, KR Puram, Banashankari, Jayanagar, Rajajinagar, Vijayanagar, Kempegowda International Airport) plus Kaggle corridors.
- **Road Network & Traffic Signals (`roads`, `road_segments`, `intersections`, `traffic_signals`)**: Queried from OpenStreetMap Overpass API (`way["highway"~"^(motorway|trunk|primary|secondary)$"]["name"]` and `node["highway"="traffic_signals"]`).

## Network Graph & Hotspot Spatial Analysis
- **Road Centrality (NetworkX)**: Constructed an undirected weighted graph (Haversine km edge lengths, node snapping at `0.0001°` ~ 11 m) to compute **degree centrality** and **betweenness centrality**. Structural centrality is explicitly distinguished from real-world congestion.
- **Accident Hotspot Clustering**:
  - When uploaded OpenCity crash coordinates exist: **Haversine DBSCAN** (`eps_km / 6371.0`) + **Gaussian KDE** (`scipy.stats.gaussian_kde`).
  - When OpenCity CSV is pending upload: corridor spatial grid aggregation over historical `Incident Reports` labeled strictly as `HISTORICAL ACCIDENT CONCENTRATION`, paired with exposure-adjusted risk (`incidents / (mean_volume / 1000)`) where traffic volume exposure data exists.
