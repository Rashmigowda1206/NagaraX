from sqlalchemy import text
from sqlalchemy.engine import Engine


POWERBI_VIEWS_SQL = {
    "vw_powerbi_traffic_volume": """
        SELECT
            t.id,
            t.observed_date,
            t.area_name,
            t.road_name,
            t.traffic_volume,
            t.average_speed,
            t.travel_time_index,
            t.congestion_level,
            t.road_capacity_utilization,
            t.congestion_category,
            t.weather_conditions,
            t.roadwork_activity,
            t.data_mode,
            t.source,
            t.lat,
            t.lon
        FROM traffic_observations t
    """,
    "vw_powerbi_congestion_summary": """
        SELECT
            area_name,
            road_name,
            data_mode,
            COUNT(*) AS observation_count,
            ROUND(AVG(congestion_level), 2) AS avg_congestion_score,
            ROUND(AVG(average_speed), 2) AS avg_speed_kph,
            ROUND(AVG(travel_time_index), 3) AS avg_travel_time_index,
            ROUND(AVG(traffic_volume), 0) AS avg_traffic_volume,
            MAX(observed_date) AS latest_observed_date
        FROM traffic_observations
        GROUP BY area_name, road_name, data_mode
    """,
    "vw_powerbi_accident_hotspots": """
        SELECT
            id,
            hotspot_code,
            area_name,
            location_label,
            method,
            classification_label,
            record_count,
            exposure_adjusted_risk,
            center_lat,
            center_lon,
            radius_m,
            data_period,
            source,
            computed_at
        FROM accident_hotspots
    """,
    "vw_powerbi_accident_severity": """
        SELECT
            area_name,
            severity,
            COUNT(*) AS crash_count,
            SUM(fatalities) AS total_fatalities,
            SUM(injuries) AS total_injuries,
            MIN(occurred_date) AS first_date,
            MAX(occurred_date) AS latest_date,
            source
        FROM accident_records
        GROUP BY area_name, severity, source
    """,
    "vw_powerbi_traffic_violations": """
        SELECT
            area_name,
            violation_category,
            SUM(violation_count) AS total_violations,
            SUM(COALESCE(fine_amount_inr, 0)) AS total_fine_inr,
            MIN(recorded_date) AS first_date,
            MAX(recorded_date) AS latest_date,
            geographic_precision,
            source
        FROM traffic_violations
        GROUP BY area_name, violation_category, geographic_precision, source
    """,
    "vw_powerbi_peak_trends": """
        SELECT
            observed_date,
            area_name,
            AVG(traffic_volume) AS avg_volume,
            AVG(congestion_level) AS avg_congestion,
            AVG(average_speed) AS avg_speed,
            SUM(incident_reports) AS total_incidents
        FROM traffic_observations
        GROUP BY observed_date, area_name
    """,
    "vw_powerbi_model_predictions": """
        SELECT
            p.id,
            m.model_key,
            m.algorithm,
            m.version,
            p.task_name,
            p.area_name,
            p.road_name,
            p.target_date,
            p.predicted_value,
            p.confidence_score,
            p.created_at
        FROM prediction_results p
        JOIN model_registry m ON m.id = p.model_id
    """,
}


def ensure_analytical_views(engine: Engine) -> None:
    """Create or replace Power BI analytical SQL views on SQLite or PostgreSQL."""
    with engine.begin() as conn:
        for view_name, select_sql in POWERBI_VIEWS_SQL.items():
            if engine.dialect.name == "postgresql":
                conn.execute(text(f"CREATE OR REPLACE VIEW {view_name} AS {select_sql}"))
            else:
                conn.execute(text(f"DROP VIEW IF EXISTS {view_name}"))
                conn.execute(text(f"CREATE VIEW {view_name} AS {select_sql}"))
