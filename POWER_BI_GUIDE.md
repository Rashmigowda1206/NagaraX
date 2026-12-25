# Power BI Integration Guide – TrafficIQ

## Available Analytical SQL Views (7)
TrafficIQ automatically creates and refreshes 7 SQL views in both **PostgreSQL + PostGIS** and the **local SQLite runtime** (`backend/app/db/powerbi_views.py`):

1. `vw_powerbi_traffic_volume` — Full cleaned traffic observations with coordinates and congestion categories.
2. `vw_powerbi_congestion_summary` — Aggregated congestion score, average speed, TTI, and volume per road/area.
3. `vw_powerbi_accident_hotspots` — Computed hotspots with `classification_label` and `exposure_adjusted_risk`.
4. `vw_powerbi_accident_severity` — Crash severity, fatalities, and injuries grouped by area and source.
5. `vw_powerbi_traffic_violations` — Area-level violation totals and fines.
6. `vw_powerbi_peak_trends` — Daily volume, congestion, speed, and incident time series by area.
7. `vw_powerbi_model_predictions` — Stored ML predictions joined with active model version metadata.

## Connecting Power BI Desktop
### Option A: Direct PostgreSQL + PostGIS Connection (Docker / Production)
1. Start the Docker stack (`docker compose up -d`).
2. In Power BI Desktop: **Get Data -> PostgreSQL database**.
3. Server: `localhost:5432`, Database: `trafficiq_blr`.
4. Select any `vw_powerbi_*` view from Navigator and click **Load**.
5. Never embed database passwords inside frontend code or commit `.env` credentials.

### Option B: Direct REST / CSV Feed (Local or Web)
- Open **Reports & Insights** in TrafficIQ and click **Export CSV** for any `vw_powerbi_*` view, or connect Power BI **Get Data -> Web** to `http://localhost:8000/api/reports/powerbi/vw_powerbi_congestion_summary?fmt=csv&limit=5000`.
