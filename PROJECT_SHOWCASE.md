# NagaraX – Project Showcase & Verified Delivery Summary

## System Identity
- **Application Name**: NagaraX – Bengaluru Smart Mobility Intelligence Platform
- **Geography**: Locked to **Bengaluru, Karnataka, India** (`12.9716° N, 77.5946° E`, zoom `11.2`, metropolitan bounds `[77.32, 12.70]`–`[77.90, 13.26]`)
- **Interface**: Theme 6 Modern Mobility Platform light SaaS design (`#F5F7FA` canvas, `#FFFFFF` cards & navigation, `#2563EB` primary blue, `#10B981` / `#0D9488` mint/teal accents, `#E5EAF0` hairline borders, `Inter` typography, Esri `World_Light_Gray` Bengaluru basemap) with responsive fixed sidebar on desktop, slide-over drawer on mobile, and 16 backend-connected modules.

## Verified Ingestion & Geospatial Coverage
- **Kaggle (`preethamgouda/banglore-city-traffic-dataset`)**: **8,936** historical records (`2022-01-01` to `2024-08-09`), **100.0%** quality score, 8 Bengaluru areas, 16 corridors, stored across `data/raw/`, `data/cleaned/`, and `data/analytical/`.
- **OpenStreetMap (Overpass & Nominatim)**: **1,100** real Bengaluru motorway/trunk/primary/secondary roads, **1,100** road segments, **287** major intersections (`12,205` graph nodes, `11,612` edges), **350** verified traffic signal nodes, and **35** resolved OSM/Nominatim locations including all 23 required landmarks.
- **Open-Meteo API**: **223** live & 2024 historical Bengaluru weather records.
- **OpenCity (`data.opencity.in`)**: Programmatic fetch returned `HTTP 403` Cloudflare challenge (`Cf-Mitigated: challenge`), accurately marked **BLOCKED** with complete CSV/Excel/GeoJSON/KML/PDF manual upload, profiling, and column-mapping UI.
- **TomTom Traffic API**: `TOMTOM_API_KEY` not provided, accurately marked **NOT CONFIGURED** with Settings integration panel.

## Verified Machine Learning Benchmarks (Chronological 80/20 Split)
- **Traffic Volume Prediction**: `LinearRegression` (`MAE 8494.94, RMSE 10458.69, R2 0.3371`), `RandomForestRegressor` (`R2 0.3116`), `GradientBoostingRegressor` (`R2 0.3235`).
- **Congestion Category Classification**: `GradientBoostingClassifier` (`Accuracy 0.6253, F1 0.5487`), `RandomForestClassifier` (`Accuracy 0.4824, F1 0.5149`), `HistGradientBoostingClassifier` (`Accuracy 0.4785, F1 0.5076`).
- **Accident / Incident Severity Proxy Classification (`incident_reports >= 2`)**: `LogisticRegression` (`F1 0.5930, ROC_AUC 0.6252`), `RandomForestClassifier` (`ROC_AUC 0.6273`), `GradientBoostingClassifier` (`ROC_AUC 0.6141`).
- **Traffic Pattern Clustering**: `KMeans (k=4)` (`Silhouette 0.3311`) and `DBSCAN` (`5` clusters).
