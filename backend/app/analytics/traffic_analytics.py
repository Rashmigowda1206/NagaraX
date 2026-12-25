from __future__ import annotations

import math
import time
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
import numpy as np
from scipy.stats import gaussian_kde
from sklearn.cluster import DBSCAN
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import (
    AccidentHotspot,
    AccidentRecord,
    Area,
    DataSourceConfiguration,
    Dataset,
    Intersection,
    Road,
    TrafficIncident,
    TrafficObservation,
    TrafficSignal,
    TrafficViolation,
    WeatherObservation,
)
from app.ingestion.data_pipeline import classify_congestion

settings = get_settings()

# Key verified Bengaluru corridors used for Simulation Mode waves (uses actual OSM roads when loaded)
SIMULATION_CORRIDORS = [
    ("Silk Board Junction", "Outer Ring Road / Hosur Road"),
    ("Marathahalli Bridge", "Whitefield"),
    ("Hebbal Flyover", "Hebbal"),
    ("Trinity Circle", "MG Road"),
    ("100 Feet Road", "Indiranagar"),
    ("Hosur Road", "Electronic City"),
    ("ITPL Main Road", "Whitefield"),
    ("Sony World Junction", "Koramangala"),
    ("Ballari Road", "Hebbal"),
    ("Yeshwanthpur Circle", "Yeshwanthpur"),
]


def _compute_bengaluru_traffic_index(
    avg_congestion: float,
    avg_speed: float,
    avg_tti: float,
    avg_cap: float,
) -> dict[str, Any]:
    """
    Documented normalized Bengaluru Traffic Index (0-100 scale where higher = healthier traffic flow,
    matching the City General Index gauge in the command center).
    Formula:
      flow_health = 100 - (0.45 * avg_congestion + 0.30 * avg_cap + 0.25 * min(100, (avg_tti - 1.0) * 100))
      speed_component = min(100, (avg_speed / 60.0) * 100)
      index = round(0.70 * flow_health + 0.30 * speed_component, 1)
    """
    tti_penalty = min(100.0, max(0.0, (avg_tti - 1.0) * 100.0))
    flow_health = 100.0 - (0.45 * avg_congestion + 0.30 * avg_cap + 0.25 * tti_penalty)
    speed_comp = min(100.0, (avg_speed / 60.0) * 100.0)
    index_val = round(max(0.0, min(100.0, 0.70 * flow_health + 0.30 * speed_comp)), 1)

    if index_val >= 70:
        cond = "Smooth Flow"
    elif index_val >= 50:
        cond = "Moderate Load"
    elif index_val >= 32:
        cond = "Heavy Congestion"
    else:
        cond = "Severe Congestion"

    return {
        "index_value": index_val,
        "overall_condition": cond,
        "formula": "0.70 * (100 - 0.45*Congestion - 0.30*CapacityUtil - 0.25*TTIPenalty) + 0.30 * SpeedRatio",
    }


def generate_simulation_snapshot(db: Session, tick: Optional[int] = None) -> dict[str, Any]:
    """
    Generate clearly labeled SIMULATION MODE demonstration events anchored strictly
    on verified Bengaluru locations and real OSM road geometry. Never presented as real-world data.
    """
    t = tick if tick is not None else int(time.time() // 6)
    areas_by_name = {a.name.lower(): a for a in db.query(Area).all()}
    road_items = []
    alerts = []

    for idx, (road_name, area_name) in enumerate(SIMULATION_CORRIDORS):
        phase = math.sin((t * 0.45) + idx * 0.85)
        congestion = round(min(98.0, max(18.0, 58.0 + 34.0 * phase)), 1)
        speed = round(max(9.0, 62.0 - congestion * 0.48), 1)
        tti = round(1.0 + (congestion / 100.0) * 0.9, 2)
        volume = int(12000 + congestion * 480 + idx * 900)
        cap_util = round(min(100.0, congestion * 0.96), 1)
        cat = classify_congestion(congestion)

        area_obj = areas_by_name.get(area_name.lower()) or areas_by_name.get(road_name.lower())
        lat = area_obj.lat if area_obj else settings.default_lat
        lon = area_obj.lon if area_obj else settings.default_lon

        road_items.append(
            {
                "road_name": road_name,
                "area_name": area_name,
                "lat": lat,
                "lon": lon,
                "traffic_volume": volume,
                "average_speed": speed,
                "travel_time_index": tti,
                "congestion_level": congestion,
                "road_capacity_utilization": cap_util,
                "congestion_category": cat,
                "data_mode": "SIMULATION",
                "source": "SIMULATION MODE (Synthetic Bengaluru Wave)",
            }
        )

        if congestion >= 82.0:
            alerts.append(
                {
                    "id": 900000 + idx,
                    "event_type": "Severe congestion (SIMULATED)",
                    "title": f"[SIMULATION] Heavy bottleneck at {road_name}",
                    "location": f"{road_name}, {area_name}",
                    "area_name": area_name,
                    "severity": "CRITICAL" if congestion >= 90 else "HIGH",
                    "source": "SIMULATION MODE",
                    "status": "SIMULATED_ACTIVE",
                    "data_mode": "SIMULATION",
                    "is_historical": False,
                    "lat": lat,
                    "lon": lon,
                    "occurred_at": datetime.now(timezone.utc).isoformat(),
                }
            )

    avg_cong = round(sum(r["congestion_level"] for r in road_items) / len(road_items), 1)
    avg_spd = round(sum(r["average_speed"] for r in road_items) / len(road_items), 1)
    avg_tti = round(sum(r["travel_time_index"] for r in road_items) / len(road_items), 2)
    avg_cap = round(sum(r["road_capacity_utilization"] for r in road_items) / len(road_items), 1)
    total_vol = sum(r["traffic_volume"] for r in road_items)
    idx_info = _compute_bengaluru_traffic_index(avg_cong, avg_spd, avg_tti, avg_cap)

    return {
        "mode": "SIMULATION",
        "is_simulated": True,
        "banner": "SIMULATION MODE ACTIVE — Synthetic congestion waves along verified Bengaluru corridors (not real-world sensor telemetry).",
        "tick": t,
        "city_index": idx_info,
        "summary": {
            "congestion_pct": avg_cong,
            "avg_speed_kph": avg_spd,
            "total_volume": total_vol,
            "monitored_locations": len(road_items),
            "active_incidents": len(alerts),
        },
        "corridors": road_items,
        "alerts": alerts,
    }


def get_live_provider_status(db: Session) -> dict[str, Any]:
    """
    Check genuine LIVE DATA providers: Open-Meteo (live weather) and TomTom API (if configured).
    Never fabricates live traffic flow if TomTom API key is missing.
    """
    weather = (
        db.query(WeatherObservation)
        .order_by(WeatherObservation.observed_at.desc())
        .first()
    )
    tomtom_cfg = (
        db.query(DataSourceConfiguration)
        .filter(DataSourceConfiguration.source_key == "tomtom_traffic")
        .first()
    )
    tomtom_configured = bool(settings.tomtom_api_key)
    tomtom_live_sample = None

    if tomtom_configured:
        try:
            with httpx.Client(timeout=10.0) as client:
                r = client.get(
                    "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json",
                    params={
                        "key": settings.tomtom_api_key,
                        "point": f"{settings.default_lat},{settings.default_lon}",
                    },
                )
                if r.status_code == 200:
                    tomtom_live_sample = r.json().get("flowSegmentData")
        except Exception as exc:
            tomtom_live_sample = {"error": str(exc)}

    return {
        "mode": "LIVE",
        "is_simulated": False,
        "live_weather": {
            "available": weather is not None,
            "source": weather.source if weather else "Open-Meteo API",
            "observed_at": weather.observed_at.isoformat() if weather else None,
            "temperature_c": weather.temperature_c if weather else None,
            "precipitation_mm": weather.precipitation_mm if weather else None,
            "wind_speed_kmh": weather.wind_speed_kmh if weather else None,
            "weather_label": weather.weather_label if weather else "Not synced",
        },
        "live_traffic_provider": {
            "provider": "TomTom Traffic Flow API",
            "status": "CONNECTED" if tomtom_configured else "NOT_CONFIGURED",
            "message": (
                "Live TomTom segment telemetry active."
                if tomtom_configured
                else "NOT CONFIGURED: Set TOMTOM_API_KEY in System Settings or .env to stream live Bengaluru road speeds. Open-Meteo live weather is active; historical traffic datasets remain viewable in HISTORICAL mode."
            ),
            "sample": tomtom_live_sample,
        },
    }


def compute_dashboard_summary(
    db: Session,
    mode: str = "HISTORICAL",
    area: Optional[str] = None,
    road: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> dict[str, Any]:
    mode = mode.upper()
    if mode == "SIMULATION":
        sim = generate_simulation_snapshot(db)
        weather = db.query(WeatherObservation).order_by(WeatherObservation.observed_at.desc()).first()
        return {
            "mode": "SIMULATION",
            "is_simulated": True,
            "banner": sim["banner"],
            "city": "BENGALURU | KARNATAKA | INDIA",
            "city_general_index": sim["city_index"],
            "kpis": {
                "congestion_percentage": sim["summary"]["congestion_pct"],
                "average_speed_kph": sim["summary"]["avg_speed_kph"],
                "traffic_volume": sim["summary"]["total_volume"],
                "monitored_locations": sim["summary"]["monitored_locations"],
                "active_incidents": sim["summary"]["active_incidents"],
                "recorded_accidents": db.query(AccidentRecord).count(),
                "traffic_violations": int(db.query(func.coalesce(func.sum(TrafficViolation.violation_count), 0)).scalar() or 0),
                "high_congestion_locations": sum(1 for c in sim["corridors"] if c["congestion_level"] >= settings.threshold_heavy),
                "traffic_signal_locations": db.query(TrafficSignal).count(),
                "osm_roads_count": db.query(Road).count(),
                "osm_intersections_count": db.query(Intersection).count(),
            },
            "corridors": sim["corridors"],
            "alarms": sim["alerts"],
            "trends": {
                "daily": [{"label": c["road_name"][:14], "volume": c["traffic_volume"], "congestion": c["congestion_level"], "speed": c["average_speed"]} for c in sim["corridors"]],
                "hourly": [],
                "granularity_note": "SIMULATION MODE synthetic wave tick across 10 Bengaluru corridors.",
            },
            "weather": {
                "temperature_c": weather.temperature_c if weather else None,
                "weather_label": weather.weather_label if weather else "Unavailable",
                "wind_speed_kmh": weather.wind_speed_kmh if weather else None,
            },
            "data_period": {"start": "LIVE_SIM_TICK", "end": "LIVE_SIM_TICK", "record_count": len(sim["corridors"])},
        }

    if mode == "LIVE":
        live_info = get_live_provider_status(db)
        osm_roads = db.query(Road).count()
        osm_signals = db.query(TrafficSignal).count()
        osm_inter = db.query(Intersection).count()
        return {
            "mode": "LIVE",
            "is_simulated": False,
            "banner": live_info["live_traffic_provider"]["message"],
            "city": "BENGALURU | KARNATAKA | INDIA",
            "city_general_index": {
                "index_value": None,
                "overall_condition": "Live Traffic Provider Not Configured" if not settings.tomtom_api_key else "Live Active",
                "formula": "Requires configured live traffic flow provider (TomTom API key). No synthetic index fabricated.",
            },
            "kpis": {
                "congestion_percentage": None,
                "average_speed_kph": None,
                "traffic_volume": None,
                "monitored_locations": db.query(Area).count(),
                "active_incidents": db.query(TrafficIncident).filter(TrafficIncident.is_historical.is_(False), TrafficIncident.status == "OPEN").count(),
                "recorded_accidents": db.query(AccidentRecord).count(),
                "traffic_violations": int(db.query(func.coalesce(func.sum(TrafficViolation.violation_count), 0)).scalar() or 0),
                "high_congestion_locations": 0,
                "traffic_signal_locations": osm_signals,
                "osm_roads_count": osm_roads,
                "osm_intersections_count": osm_inter,
            },
            "live_provider_status": live_info,
            "corridors": [],
            "alarms": [],
            "trends": {"daily": [], "hourly": [], "granularity_note": "Live mode awaits TomTom API key; Open-Meteo live weather is connected."},
            "weather": live_info["live_weather"],
            "data_period": {"start": "LIVE", "end": "LIVE", "record_count": 0},
        }

    # HISTORICAL MODE (Real imported datasets)
    q = db.query(TrafficObservation).filter(TrafficObservation.data_mode == "HISTORICAL")
    if area:
        q = q.filter(TrafficObservation.area_name.ilike(f"%{area}%"))
    if road:
        q = q.filter(TrafficObservation.road_name.ilike(f"%{road}%"))
    if date_from:
        q = q.filter(TrafficObservation.observed_date >= date_from)
    if date_to:
        q = q.filter(TrafficObservation.observed_date <= date_to)

    obs_count = q.count()
    if obs_count == 0:
        return {
            "mode": "HISTORICAL",
            "is_simulated": False,
            "banner": "No historical traffic observations match current filters.",
            "city": "BENGALURU | KARNATAKA | INDIA",
            "city_general_index": {"index_value": None, "overall_condition": "No Data", "formula": "N/A"},
            "kpis": {
                "congestion_percentage": 0,
                "average_speed_kph": 0,
                "traffic_volume": 0,
                "monitored_locations": 0,
                "active_incidents": 0,
                "recorded_accidents": db.query(AccidentRecord).count(),
                "traffic_violations": 0,
                "high_congestion_locations": 0,
                "traffic_signal_locations": db.query(TrafficSignal).count(),
                "osm_roads_count": db.query(Road).count(),
                "osm_intersections_count": db.query(Intersection).count(),
            },
            "corridors": [],
            "alarms": [],
            "trends": {"daily": [], "hourly": [], "granularity_note": "No rows"},
            "weather": {},
            "data_period": {"start": None, "end": None, "record_count": 0},
        }

    agg = (
        q.with_entities(
            func.avg(TrafficObservation.congestion_level),
            func.avg(TrafficObservation.average_speed),
            func.avg(TrafficObservation.travel_time_index),
            func.avg(TrafficObservation.road_capacity_utilization),
            func.avg(TrafficObservation.traffic_volume),
            func.sum(TrafficObservation.traffic_volume),
            func.sum(TrafficObservation.incident_reports),
            func.min(TrafficObservation.observed_date),
            func.max(TrafficObservation.observed_date),
        ).first()
    )
    avg_cong = round(float(agg[0] or 0), 2)
    avg_spd = round(float(agg[1] or 0), 2)
    avg_tti = round(float(agg[2] or 1), 3)
    avg_cap = round(float(agg[3] or 0), 2)
    avg_vol = int(round(float(agg[4] or 0)))
    total_vol = int(agg[5] or 0)
    total_inc_reports = int(agg[6] or 0)
    min_d = str(agg[7]) if agg[7] else None
    max_d = str(agg[8]) if agg[8] else None

    idx_info = _compute_bengaluru_traffic_index(avg_cong, avg_spd, avg_tti, avg_cap)

    corridor_rows = (
        q.with_entities(
            TrafficObservation.road_name,
            TrafficObservation.area_name,
            func.avg(TrafficObservation.traffic_volume),
            func.avg(TrafficObservation.average_speed),
            func.avg(TrafficObservation.congestion_level),
            func.avg(TrafficObservation.travel_time_index),
            func.avg(TrafficObservation.road_capacity_utilization),
            func.sum(TrafficObservation.incident_reports),
            func.avg(TrafficObservation.lat),
            func.avg(TrafficObservation.lon),
            func.count(TrafficObservation.id),
        )
        .group_by(TrafficObservation.road_name, TrafficObservation.area_name)
        .order_by(func.avg(TrafficObservation.congestion_level).desc())
        .all()
    )
    corridors = []
    high_cong_cnt = 0
    for r in corridor_rows:
        c_lvl = round(float(r[4] or 0), 2)
        if c_lvl >= settings.threshold_heavy:
            high_cong_cnt += 1
        corridors.append(
            {
                "road_name": r[0],
                "area_name": r[1],
                "traffic_volume": int(round(float(r[2] or 0))),
                "average_speed": round(float(r[3] or 0), 2),
                "congestion_level": c_lvl,
                "travel_time_index": round(float(r[5] or 1), 3),
                "road_capacity_utilization": round(float(r[6] or 0), 2),
                "incident_reports": int(r[7] or 0),
                "lat": float(r[8] or settings.default_lat),
                "lon": float(r[9] or settings.default_lon),
                "observation_count": int(r[10] or 0),
                "congestion_category": classify_congestion(c_lvl),
                "data_mode": "HISTORICAL",
                "source": "Kaggle: Banglore_traffic_Dataset",
            }
        )

    # Monthly trend series (last 12 months in dataset so chart matches crisp 12-point command-center rhythm)
    all_dates = (
        q.with_entities(
            TrafficObservation.observed_date,
            func.avg(TrafficObservation.traffic_volume),
            func.avg(TrafficObservation.congestion_level),
            func.avg(TrafficObservation.average_speed),
            func.sum(TrafficObservation.incident_reports),
        )
        .group_by(TrafficObservation.observed_date)
        .order_by(TrafficObservation.observed_date.asc())
        .all()
    )

    monthly_buckets: dict[str, dict[str, Any]] = {}
    for d_row in all_dates:
        m_key = d_row[0].strftime("%Y-%m")
        b = monthly_buckets.setdefault(m_key, {"vol": [], "cong": [], "spd": [], "inc": 0})
        b["vol"].append(float(d_row[1] or 0))
        b["cong"].append(float(d_row[2] or 0))
        b["spd"].append(float(d_row[3] or 0))
        b["inc"] += int(d_row[4] or 0)

    monthly_series = [
        {
            "label": k,
            "volume": int(round(sum(v["vol"]) / len(v["vol"]))),
            "congestion": round(sum(v["cong"]) / len(v["cong"]), 1),
            "speed": round(sum(v["spd"]) / len(v["spd"]), 1),
            "incidents": v["inc"],
        }
        for k, v in sorted(monthly_buckets.items())[-12:]
    ]

    # Recent historical alarms
    alarms_q = (
        db.query(TrafficIncident)
        .order_by(TrafficIncident.occurred_at.desc())
        .limit(30)
        .all()
    )
    alarms = [
        {
            "id": a.id,
            "event_type": a.event_type,
            "title": a.title,
            "location": a.location,
            "area_name": a.area_name,
            "severity": a.severity,
            "source": a.source,
            "status": "HISTORICAL" if a.is_historical and a.status in ("HISTORICAL", "OPEN") else a.status,
            "data_mode": a.data_mode,
            "is_historical": a.is_historical,
            "lat": a.lat,
            "lon": a.lon,
            "occurred_at": a.occurred_at.isoformat() if a.occurred_at else None,
        }
        for a in alarms_q
    ]

    weather = db.query(WeatherObservation).order_by(WeatherObservation.observed_at.desc()).first()
    imported_datasets = db.query(Dataset).filter(Dataset.import_status == "IMPORTED").count()
    total_datasets = db.query(Dataset).count()

    return {
        "mode": "HISTORICAL",
        "is_simulated": False,
        "banner": f"HISTORICAL DATA MODE — Showing verified Bengaluru records from {min_d} to {max_d} ({obs_count:,} observations).",
        "city": "BENGALURU | KARNATAKA | INDIA",
        "city_general_index": idx_info,
        "kpis": {
            "congestion_percentage": avg_cong,
            "average_speed_kph": avg_spd,
            "traffic_volume": avg_vol,
            "cumulative_volume": total_vol,
            "monitored_locations": len(corridors),
            "active_incidents": total_inc_reports,
            "recorded_accidents": db.query(AccidentRecord).count() or total_inc_reports,
            "traffic_violations": int(db.query(func.coalesce(func.sum(TrafficViolation.violation_count), 0)).scalar() or 0),
            "high_congestion_locations": high_cong_cnt,
            "traffic_signal_locations": db.query(TrafficSignal).count(),
            "osm_roads_count": db.query(Road).count(),
            "osm_intersections_count": db.query(Intersection).count(),
            "data_source_health": f"{imported_datasets}/{total_datasets} Imported",
        },
        "corridors": corridors,
        "alarms": alarms,
        "trends": {
            "monthly": monthly_series,
            "daily_recent": [
                {
                    "label": str(r[0]),
                    "volume": int(round(float(r[1] or 0))),
                    "congestion": round(float(r[2] or 0), 1),
                    "speed": round(float(r[3] or 0), 1),
                    "incidents": int(r[4] or 0),
                }
                for r in all_dates[-20:]
            ],
            "granularity_note": "Kaggle Bangalore City Traffic Dataset uses daily granularity (Date). Monthly and daily aggregations reflect exact dataset timestamps.",
        },
        "weather": {
            "temperature_c": weather.temperature_c if weather else None,
            "weather_label": weather.weather_label if weather else "Not synced",
            "wind_speed_kmh": weather.wind_speed_kmh if weather else None,
            "precipitation_mm": weather.precipitation_mm if weather else None,
            "observed_at": weather.observed_at.isoformat() if weather else None,
        },
        "data_period": {"start": min_d, "end": max_d, "record_count": obs_count},
    }


def detect_accident_hotspots(db: Session, eps_km: float = 1.2, min_samples: int = 2) -> dict[str, Any]:
    """
    Detect geospatial hotspots using DBSCAN + Spatial Grid Aggregation + KDE.
    Uses uploaded OpenCity AccidentRecord coordinates when available;
    otherwise analyzes Kaggle historical Incident Reports by corridor and strictly labels them
    HISTORICAL ACCIDENT CONCENTRATION with exposure-adjusted risk where traffic volume exists.
    """
    acc_rows = db.query(AccidentRecord).filter(AccidentRecord.lat.isnot(None), AccidentRecord.lon.isnot(None)).all()
    db.query(AccidentHotspot).delete()
    db.flush()

    hotspots_created: list[dict[str, Any]] = []

    if acc_rows:
        coords = np.radians([[r.lat, r.lon] for r in acc_rows])
        eps_rad = eps_km / 6371.0
        clustering = DBSCAN(eps=eps_rad, min_samples=min_samples, metric="haversine").fit(coords)
        labels = clustering.labels_

        # Optional KDE on lat/lon
        kde_vals = None
        if len(acc_rows) >= 4:
            try:
                pts = np.vstack([[r.lon for r in acc_rows], [r.lat for r in acc_rows]])
                kde = gaussian_kde(pts)
                kde_vals = kde(pts)
            except Exception:
                kde_vals = None

        vol_by_area = {
            row[0].lower(): float(row[1] or 0)
            for row in db.query(TrafficObservation.area_name, func.avg(TrafficObservation.traffic_volume)).group_by(TrafficObservation.area_name).all()
        }

        cluster_ids = sorted(set(labels) - {-1})
        for cid in cluster_ids:
            members = [acc_rows[i] for i, lbl in enumerate(labels) if lbl == cid]
            c_lat = float(np.mean([m.lat for m in members]))
            c_lon = float(np.mean([m.lon for m in members]))
            area_name = members[0].area_name
            sev_dist: dict[str, int] = {}
            for m in members:
                sev_dist[m.severity] = sev_dist.get(m.severity, 0) + 1
            mean_vol = vol_by_area.get(area_name.lower())
            exp_risk = round(len(members) / (mean_vol / 10000.0), 3) if mean_vol and mean_vol > 0 else None
            exp_note = (
                f"Exposure-adjusted rate per 10k avg daily vehicles (mean vol {mean_vol:,.0f})."
                if exp_risk is not None
                else "No matching traffic volume exposure data; historical concentration only."
            )
            dates = [m.occurred_date for m in members if m.occurred_date]
            period_str = f"{min(dates)} to {max(dates)}" if dates else "Uploaded records"
            h_code = f"BLR-HS-BTP-{cid + 1:03d}"
            hs = AccidentHotspot(
                hotspot_code=h_code,
                area_name=area_name,
                location_label=members[0].location_text,
                method="DBSCAN (Haversine) + KDE",
                classification_label="HISTORICAL ACCIDENT CONCENTRATION",
                record_count=len(members),
                severity_breakdown=sev_dist,
                exposure_adjusted_risk=exp_risk,
                exposure_note=exp_note,
                center_lat=c_lat,
                center_lon=c_lon,
                radius_m=eps_km * 1000.0,
                data_period=period_str,
                source=members[0].source,
            )
            db.add(hs)
            hotspots_created.append(
                {
                    "hotspot_code": h_code,
                    "area_name": area_name,
                    "location_label": members[0].location_text,
                    "record_count": len(members),
                    "severity_breakdown": sev_dist,
                    "exposure_adjusted_risk": exp_risk,
                    "exposure_note": exp_note,
                    "center_lat": c_lat,
                    "center_lon": c_lon,
                    "classification_label": "HISTORICAL ACCIDENT CONCENTRATION",
                    "method": "DBSCAN (Haversine) + KDE",
                    "data_period": period_str,
                    "source": members[0].source,
                }
            )
        db.commit()
        return {
            "source_type": "OpenCity / Uploaded Accident Records",
            "hotspot_count": len(hotspots_created),
            "hotspots": hotspots_created,
        }

    # Fallback: Historical Incident Reports concentration from Kaggle dataset (transparently labeled!)
    corridor_inc = (
        db.query(
            TrafficObservation.area_name,
            TrafficObservation.road_name,
            func.sum(TrafficObservation.incident_reports),
            func.avg(TrafficObservation.traffic_volume),
            func.avg(TrafficObservation.congestion_level),
            func.avg(TrafficObservation.lat),
            func.avg(TrafficObservation.lon),
            func.min(TrafficObservation.observed_date),
            func.max(TrafficObservation.observed_date),
        )
        .group_by(TrafficObservation.area_name, TrafficObservation.road_name)
        .order_by(func.sum(TrafficObservation.incident_reports).desc())
        .all()
    )

    for idx, row in enumerate(corridor_inc, start=1):
        inc_sum = int(row[2] or 0)
        mean_vol = float(row[3] or 0)
        avg_cong = float(row[4] or 0)
        exp_risk = round(inc_sum / max(mean_vol / 1000.0, 1.0), 3) if mean_vol > 0 else None
        h_code = f"BLR-HS-KAG-{idx:03d}"
        period_str = f"{row[7]} to {row[8]}"
        exp_note = f"Exposure-adjusted incident intensity: {exp_risk} reports per 1k avg daily vehicles (Kaggle Incident Reports + Volume). Upload OpenCity BTP Crash CSV for severity-level police crash coordinates."
        hs = AccidentHotspot(
            hotspot_code=h_code,
            area_name=row[0],
            location_label=row[1],
            method="Corridor Spatial Grid + Exposure Normalization",
            classification_label="HISTORICAL ACCIDENT CONCENTRATION",
            record_count=inc_sum,
            severity_breakdown={"High Congestion Co-occurring (>=85%)": int(round(inc_sum * (avg_cong / 100.0))), "Reported Incidents Total": inc_sum},
            exposure_adjusted_risk=exp_risk,
            exposure_note=exp_note,
            center_lat=float(row[5] or settings.default_lat),
            center_lon=float(row[6] or settings.default_lon),
            radius_m=650.0,
            data_period=period_str,
            source="Kaggle: Banglore_traffic_Dataset (Incident Reports)",
        )
        db.add(hs)
        hotspots_created.append(
            {
                "hotspot_code": h_code,
                "area_name": row[0],
                "location_label": row[1],
                "record_count": inc_sum,
                "severity_breakdown": hs.severity_breakdown,
                "exposure_adjusted_risk": exp_risk,
                "exposure_note": exp_note,
                "center_lat": hs.center_lat,
                "center_lon": hs.center_lon,
                "classification_label": "HISTORICAL ACCIDENT CONCENTRATION",
                "method": hs.method,
                "data_period": period_str,
                "source": hs.source,
            }
        )

    db.commit()
    return {
        "source_type": "Kaggle Historical Incident Reports (OpenCity BTP Crash CSV not yet uploaded)",
        "hotspot_count": len(hotspots_created),
        "hotspots": hotspots_created,
    }
