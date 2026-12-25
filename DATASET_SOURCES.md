# Dataset Sources & Access Status – TrafficIQ

| # | Dataset / Source | Platform | Format | Status in Environment | License / Notes |
|---|---|---|---|---|---|
| 1 | Bangalore City Traffic Dataset (`preethamgouda/banglore-city-traffic-dataset`) | Kaggle | CSV (ZIP) | **CONNECTED** (HTTP 200) | Primary historical traffic volume, speed, congestion, TTI, weather, roadwork dataset (8,936 rows, 2022-01-01 to 2024-08-09). |
| 2 | Bengaluru Road Crashes | OpenCity (`data.opencity.in`) | CSV / GeoJSON | **BLOCKED (Cloudflare 403)** | Programmatic fetch blocked by Cloudflare challenge (`Cf-Mitigated: challenge`). Manual browser download + Dataset Management UI upload supported. |
| 3 | Bengaluru Traffic Violations | OpenCity (`data.opencity.in`) | CSV / Excel | **BLOCKED (Cloudflare 403)** | Automated fetch blocked by Cloudflare challenge. Manual download + UI upload supported (area-level precision preserved). |
| 4 | Bengaluru Traffic Signal Data | OpenCity (`data.opencity.in`) | CSV / KML | **BLOCKED (Cloudflare 403)** | Automated fetch blocked by Cloudflare challenge. OpenStreetMap `highway=traffic_signals` provides verified Bengaluru signal locations; upload OpenCity KML/CSV manually for BTP attributes. |
| 5 | Bengaluru Road Safety Report 2024 | OpenCity (`data.opencity.in`) | PDF | **BLOCKED (Cloudflare 403)** | Automated fetch blocked by Cloudflare challenge. PDF table extraction (`pdfplumber`) available via UI upload. |
| 6 | OpenStreetMap (Nominatim & Overpass) | OpenStreetMap | JSON / GeoJSON | **CONNECTED** | Real Bengaluru road geometries, intersections, verified 23+ landmarks, and signal nodes. Does NOT provide live traffic conditions. |
| 7 | Geofabrik India Extracts | Geofabrik | `.osm.pbf` | **AVAILABLE** (HTTP 200) | Regional PBF extract links verified for offline GIS workflows. |
| 8 | Open-Meteo Weather API | Open-Meteo | JSON API | **CONNECTED** (HTTP 200) | Live weather + 2024 daily historical weather for `(12.9716, 77.5946)` (`CC BY 4.0`). |
| 9 | TomTom Traffic Flow API | TomTom Developer | REST JSON | **NOT CONFIGURED** | Requires `TOMTOM_API_KEY`. Configure via `.env` or System Settings page. |
| 10 | Administrator Custom Uploads | Local / UI Upload | CSV, XLSX, GeoJSON, KML, PDF | **READY** | Interactive preview, profiling, schema mapping, and validation. |
