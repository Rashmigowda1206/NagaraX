# Automated & End-to-End Testing Report – NagaraX (Bengaluru)

## 1. Backend Automated Tests (`pytest`)
Command:
```powershell
& "C:\Program Files\WindowsApps\PythonSoftwareFoundation.Python.3.13_3.13.3824.0_x64__qbz5n2kfra8p0\python3.13.exe" -u backend\run_local.py test
```
Result: **6 passed, 0 failed** (`backend/tests/test_api_and_pipelines.py`, `11.87s`):
1. `test_health_and_locked_bengaluru_city`: Verified `GET /api/health` (`HEALTHY`) and `GET /api/cities` locked to Bengaluru (`12.9716, 77.5946`).
2. `test_required_bengaluru_locations_searchable`: Verified `GET /api/map/search` returns valid Bengaluru-bounded coordinates for all 23 required landmarks (MG Road, Trinity Circle, Brigade Road, Cubbon Park, Majestic, KR Market, Silk Board Junction, Electronic City, Koramangala, HSR Layout, Indiranagar, Whitefield, Marathahalli, Bellandur, Outer Ring Road, Hebbal, Yeshwanthpur, KR Puram, Banashankari, Jayanagar, Rajajinagar, Vijayanagar, Kempegowda International Airport).
3. `test_geospatial_bounds_and_osm_layers`: Verified out-of-bounds rejection (`28.6139, 77.2090` Delhi, `40.7128, -74.0060` NYC), congestion threshold categorization, and `>= 500` OSM roads, `>= 100` OSM signals, and hotspots in GeoJSON.
4. `test_real_kaggle_import_and_operating_modes`: Verified `8,936` imported Kaggle observations (`2022-01-01` to `2024-08-09`) in `HISTORICAL` mode, `LIVE` mode non-fabrication, and `SIMULATION` mode synthetic banner.
5. `test_auth_rbac_and_data_sources_and_upload`: Verified 401 unauthenticated rejection, 403 RBAC role enforcement (`operator` blocked on `/api/auth/users`), 200 `admin` access, CSV preview/profile detecting out-of-bounds coordinate (`51.5074, -0.1278`), and honest Data Source statuses (`opencity_road_crashes`: `BLOCKED`, `kaggle_traffic_pulse`: `CONNECTED`).
6. `test_ml_prediction_and_reports_and_powerbi`: Verified `>= 10` registered ML models, Joblib prediction endpoint (`POST /api/predictions`), PDF/Excel/CSV report generation, and Power BI SQL view export (`vw_powerbi_congestion_summary`).

## 2. Frontend Build & Component Unit Tests (`tsc` + `vite build` + `vitest`)
Command:
```powershell
cd frontend
npm run build
npm test
```
Result:
- `tsc -b && vite build`: **Exited 0** (2,057 modules transformed in `8.30s`, `dist/index.html` `0.86 kB`, `dist/assets/index-DQRppNk-.css` `103.71 kB`, `dist/assets/index-Cwh-EpxB.js` `1,871.27 kB`).
- `vitest run`: **4 passed, 0 failed** (`152ms` test execution, `4.42s` total run, `frontend/src/App.test.tsx`):
  - Renders `NagaraX` top navigation (`Command Centre Overview`) locked to Bengaluru and triggers `SIMULATION` mode switch.
  - Labels historical alarms distinctly as `HISTORICAL` and filters by search text.
  - Renders all 16 modules in `NavigationDrawer` (`NagaraX` sidebar) and handles route selection.
  - Renders `BENGALURU TRAFFIC INDEX` and corridor cards in `LeftIntelligencePanel`.

## 3. Live Browser End-to-End Verification (`http://localhost:5173`)
Verified across both Desktop (`1440x900`) and Mobile (`390x844`) viewports with **0 console errors** and **0 HTTP >= 400 responses**:

### Desktop (`1440x900`)
- Verified Theme 6 Modern Mobility Platform light surfaces (`#F5F7FA` page background, `#FFFFFF` sidebar/header/cards, `#2563EB` primary accent, `#E5EAF0` borders, Inter typography) and **zero overlap** across `TopHeader` controls (`h1` `"Command Centre Overview"` `399.21px` wide with zero ellipsis truncation, `BENGALURU` pill, mode segmented control, IST clock, notifications, profile, and settings).
- Verified `RadialIndexGauge` displays the numeric index centered inside the SVG ring with the condition pill (`Heavy Congestion`) positioned `8px` cleanly below the ring.
- Verified MapLibre GL JS canvas displaying Esri `World_Light_Gray_Base` + `World_Light_Gray_Reference` tiles (`HTTP 200`, watermark-free), semantic colored Bengaluru OSM roads, clustered signals, hotspots, and `BENGALURU | KARNATAKA | INDIA` label.
- Verified Bengaluru location search & fly-to (`MG Road` -> `12.9755, 77.6068`; `Silk Board`), operating modes (`HISTORICAL` `38.4` index / `8,936` records `2022-01-01`–`2024-08-09`; `LIVE DATA` explicitly reporting unconfigured live provider; `SIMULATION` banner + alerts), and all 16 routes including Recharts visualizations, Dataset Management, Model Performance, Traffic Prediction (`31,788` / `RED` / `67.3%`), Reports & Power BI exports.

### Mobile (`390x844`)
- Verified zero horizontal page overflow (`html`/`body` width `390.40px`, `scrolledHorizontally: false`) across Overview and scrolled data views (e.g., `Dataset Management`).
- Verified responsive two-row `TopHeader` (`height: 90.10px`) where every visible control fits inside `12.00px..378.40px` (`<= 390px`) with zero pairwise overlap, and real pointer click on `nav-menu-toggle` cleanly opens the mobile slide-over `NavigationDrawer`.

## 4. Docker Compose Verification Note
- `docker` and `psql` are not installed locally on this Windows host, so `docker-compose.yml`, `backend/Dockerfile`, and `frontend/Dockerfile` were authored and reviewed for configuration completeness but `docker compose up` was **not** executed on this machine.
