from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.analytics.traffic_analytics import (
    compute_dashboard_summary,
    detect_accident_hotspots,
    generate_simulation_snapshot,
)
from app.core.config import get_settings
from app.core.security import (
    ROLE_ADMINISTRATOR,
    ROLE_DATA_ANALYST,
    ROLE_OPERATIONS_STAFF,
    ROLE_TRAFFIC_MANAGER,
    record_audit_log,
    require_roles,
)
from app.db.models import (
    AccidentHotspot,
    AccidentRecord,
    TrafficIncident,
    TrafficObservation,
    TrafficViolation,
    WeatherObservation,
)
from app.db.session import get_db

dashboard_router = APIRouter(prefix="/api/dashboard", tags=["Command Center Dashboard"])
traffic_router = APIRouter(prefix="/api/traffic", tags=["Traffic Density & Volume"])
congestion_router = APIRouter(prefix="/api/congestion", tags=["Congestion Intelligence"])
accidents_router = APIRouter(prefix="/api/accidents", tags=["Road Crashes"])
hotspots_router = APIRouter(prefix="/api/hotspots", tags=["Accident Hotspots"])
violations_router = APIRouter(prefix="/api/violations", tags=["Traffic Violations"])
peak_hours_router = APIRouter(prefix="/api/peak-hours", tags=["Peak-Hour & Temporal Analytics"])
incidents_router = APIRouter(prefix="/api/incidents", tags=["Incidents & Alarms"])

settings = get_settings()


class IncidentActionRequest(BaseModel):
    notes: Optional[str] = None


@dashboard_router.get("")
def get_dashboard(
    mode: str = "HISTORICAL",
    area: Optional[str] = None,
    road: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return compute_dashboard_summary(db, mode=mode, area=area, road=road, date_from=date_from, date_to=date_to)


@traffic_router.get("")
def get_traffic_analytics(
    area: Optional[str] = None,
    road: Optional[str] = None,
    category: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    q = db.query(TrafficObservation).filter(TrafficObservation.data_mode == "HISTORICAL")
    if area:
        q = q.filter(TrafficObservation.area_name.ilike(f"%{area}%"))
    if road:
        q = q.filter(TrafficObservation.road_name.ilike(f"%{road}%"))
    if category:
        q = q.filter(TrafficObservation.congestion_category == category.upper())
    if date_from:
        q = q.filter(TrafficObservation.observed_date >= date_from)
    if date_to:
        q = q.filter(TrafficObservation.observed_date <= date_to)

    total = q.count()
    area_summary = (
        q.with_entities(
            TrafficObservation.area_name,
            func.count(TrafficObservation.id),
            func.avg(TrafficObservation.traffic_volume),
            func.avg(TrafficObservation.average_speed),
            func.avg(TrafficObservation.road_capacity_utilization),
            func.avg(TrafficObservation.congestion_level),
        )
        .group_by(TrafficObservation.area_name)
        .order_by(func.avg(TrafficObservation.traffic_volume).desc())
        .all()
    )
    road_summary = (
        q.with_entities(
            TrafficObservation.road_name,
            TrafficObservation.area_name,
            func.avg(TrafficObservation.traffic_volume),
            func.avg(TrafficObservation.average_speed),
            func.avg(TrafficObservation.road_capacity_utilization),
            func.avg(TrafficObservation.congestion_level),
            func.avg(TrafficObservation.pedestrian_cyclist_count),
        )
        .group_by(TrafficObservation.road_name, TrafficObservation.area_name)
        .order_by(func.avg(TrafficObservation.traffic_volume).desc())
        .all()
    )
    daily_trend = (
        q.with_entities(
            TrafficObservation.observed_date,
            func.avg(TrafficObservation.traffic_volume),
            func.avg(TrafficObservation.average_speed),
            func.avg(TrafficObservation.congestion_level),
        )
        .group_by(TrafficObservation.observed_date)
        .order_by(TrafficObservation.observed_date.asc())
        .all()
    )
    weather_corr = (
        q.with_entities(
            TrafficObservation.weather_conditions,
            func.count(TrafficObservation.id),
            func.avg(TrafficObservation.traffic_volume),
            func.avg(TrafficObservation.average_speed),
            func.avg(TrafficObservation.congestion_level),
        )
        .group_by(TrafficObservation.weather_conditions)
        .all()
    )
    records = (
        q.order_by(TrafficObservation.observed_date.desc())
        .offset(offset)
        .limit(min(limit, 200))
        .all()
    )

    return {
        "total_records": total,
        "source": "Kaggle: Banglore_traffic_Dataset (Historical)",
        "area_summary": [
            {
                "area_name": r[0],
                "observations": int(r[1]),
                "avg_volume": int(round(float(r[2] or 0))),
                "avg_speed_kph": round(float(r[3] or 0), 2),
                "avg_capacity_util": round(float(r[4] or 0), 2),
                "avg_congestion": round(float(r[5] or 0), 2),
            }
            for r in area_summary
        ],
        "road_summary": [
            {
                "road_name": r[0],
                "area_name": r[1],
                "avg_volume": int(round(float(r[2] or 0))),
                "avg_speed_kph": round(float(r[3] or 0), 2),
                "avg_capacity_util": round(float(r[4] or 0), 2),
                "avg_congestion": round(float(r[5] or 0), 2),
                "avg_pedestrian_cyclist": int(round(float(r[6] or 0))),
            }
            for r in road_summary
        ],
        "daily_trends": [
            {
                "date": str(d[0]),
                "avg_volume": int(round(float(d[1] or 0))),
                "avg_speed_kph": round(float(d[2] or 0), 2),
                "avg_congestion": round(float(d[3] or 0), 2),
            }
            for d in daily_trend[-60:]
        ],
        "weather_correlation": [
            {
                "weather": w[0],
                "observations": int(w[1]),
                "avg_volume": int(round(float(w[2] or 0))),
                "avg_speed_kph": round(float(w[3] or 0), 2),
                "avg_congestion": round(float(w[4] or 0), 2),
            }
            for w in weather_corr
        ],
        "records": [
            {
                "id": rec.id,
                "date": str(rec.observed_date),
                "area_name": rec.area_name,
                "road_name": rec.road_name,
                "traffic_volume": rec.traffic_volume,
                "average_speed": round(rec.average_speed, 2),
                "congestion_level": round(rec.congestion_level, 2),
                "congestion_category": rec.congestion_category,
                "capacity_utilization": round(rec.road_capacity_utilization, 2),
                "weather": rec.weather_conditions,
                "roadwork": rec.roadwork_activity,
            }
            for rec in records
        ],
    }


@traffic_router.get("/simulation-tick")
def get_simulation_tick(tick: int = 0, db: Session = Depends(get_db)):
    return generate_simulation_snapshot(db, tick=tick)


@congestion_router.get("")
def get_congestion_intelligence(
    area: Optional[str] = None,
    moderate_min: float = 35.0,
    heavy_min: float = 65.0,
    severe_min: float = 85.0,
    mode: str = "HISTORICAL",
    db: Session = Depends(get_db),
):
    if mode.upper() == "SIMULATION":
        sim = generate_simulation_snapshot(db)
        return {
            "mode": "SIMULATION",
            "is_simulated": True,
            "thresholds": {"moderate_min": moderate_min, "heavy_min": heavy_min, "severe_min": severe_min},
            "rankings": sim["corridors"],
            "category_distribution": {},
        }

    q = db.query(TrafficObservation).filter(TrafficObservation.data_mode == "HISTORICAL")
    if area:
        q = q.filter(TrafficObservation.area_name.ilike(f"%{area}%"))

    rows = q.all()
    buckets = {"GREEN": 0, "YELLOW": 0, "ORANGE": 0, "RED": 0}
    by_road: dict[tuple[str, str], list[TrafficObservation]] = {}
    for r in rows:
        score = r.congestion_level
        if score >= severe_min:
            buckets["RED"] += 1
        elif score >= heavy_min:
            buckets["ORANGE"] += 1
        elif score >= moderate_min:
            buckets["YELLOW"] += 1
        else:
            buckets["GREEN"] += 1
        by_road.setdefault((r.road_name, r.area_name), []).append(r)

    rankings = []
    for (road_name, area_name), grp in by_road.items():
        avg_c = sum(x.congestion_level for x in grp) / len(grp)
        avg_s = sum(x.average_speed for x in grp) / len(grp)
        avg_t = sum(x.travel_time_index for x in grp) / len(grp)
        avg_v = sum(x.traffic_volume for x in grp) / len(grp)
        severe_days = sum(1 for x in grp if x.congestion_level >= severe_min)
        cat = "RED" if avg_c >= severe_min else "ORANGE" if avg_c >= heavy_min else "YELLOW" if avg_c >= moderate_min else "GREEN"
        rankings.append(
            {
                "road_name": road_name,
                "area_name": area_name,
                "observations": len(grp),
                "avg_congestion_level": round(avg_c, 2),
                "avg_speed_kph": round(avg_s, 2),
                "avg_travel_time_index": round(avg_t, 3),
                "avg_traffic_volume": int(round(avg_v)),
                "severe_days_count": severe_days,
                "category": cat,
            }
        )
    rankings.sort(key=lambda x: x["avg_congestion_level"], reverse=True)

    return {
        "mode": "HISTORICAL",
        "is_simulated": False,
        "thresholds": {"moderate_min": moderate_min, "heavy_min": heavy_min, "severe_min": severe_min},
        "total_observations": len(rows),
        "category_distribution": buckets,
        "rankings": rankings,
    }


@accidents_router.get("")
def get_accident_records(
    area: Optional[str] = None,
    severity: Optional[str] = None,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    q = db.query(AccidentRecord)
    if area:
        q = q.filter(AccidentRecord.area_name.ilike(f"%{area}%"))
    if severity:
        q = q.filter(AccidentRecord.severity == severity.upper())
    total = q.count()
    items = q.order_by(AccidentRecord.occurred_date.desc()).limit(min(limit, 300)).all()

    # Also summarize Kaggle historical incident reports
    kag_inc = (
        db.query(
            TrafficObservation.area_name,
            func.sum(TrafficObservation.incident_reports),
            func.count(TrafficObservation.id),
        )
        .group_by(TrafficObservation.area_name)
        .order_by(func.sum(TrafficObservation.incident_reports).desc())
        .all()
    )

    return {
        "uploaded_crash_records_count": total,
        "opencity_status": "BLOCKED_CLOUDFLARE_USE_MANUAL_UPLOAD" if total == 0 else "IMPORTED",
        "records": [
            {
                "id": r.id,
                "area_name": r.area_name,
                "location": r.location_text,
                "occurred_date": str(r.occurred_date) if r.occurred_date else None,
                "severity": r.severity,
                "fatalities": r.fatalities,
                "injuries": r.injuries,
                "cause": r.cause,
                "coordinate_precision": r.coordinate_precision,
                "lat": r.lat,
                "lon": r.lon,
                "is_historical": True,
                "source": r.source,
            }
            for r in items
        ],
        "kaggle_historical_incident_summary": [
            {"area_name": x[0], "total_incident_reports": int(x[1] or 0), "observations": int(x[2])}
            for x in kag_inc
        ],
    }


@hotspots_router.get("")
def list_hotspots(db: Session = Depends(get_db)):
    rows = db.query(AccidentHotspot).order_by(AccidentHotspot.record_count.desc()).all()
    return {
        "count": len(rows),
        "distinction_note": "HISTORICAL ACCIDENT CONCENTRATION reflects past event counts; ESTIMATE EXPOSURE-ADJUSTED RISK normalizes counts by vehicle volume where available.",
        "hotspots": [
            {
                "id": h.id,
                "hotspot_code": h.hotspot_code,
                "area_name": h.area_name,
                "location_label": h.location_label,
                "method": h.method,
                "classification_label": h.classification_label,
                "record_count": h.record_count,
                "severity_breakdown": h.severity_breakdown,
                "exposure_adjusted_risk": h.exposure_adjusted_risk,
                "exposure_note": h.exposure_note,
                "center_lat": h.center_lat,
                "center_lon": h.center_lon,
                "radius_m": h.radius_m,
                "data_period": h.data_period,
                "source": h.source,
            }
            for h in rows
        ],
    }


@hotspots_router.post("/detect")
def run_hotspot_detection(
    eps_km: float = 1.2,
    min_samples: int = 2,
    db: Session = Depends(get_db),
):
    return detect_accident_hotspots(db, eps_km=eps_km, min_samples=min_samples)


@violations_router.get("")
def get_traffic_violations(area: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(TrafficViolation)
    if area:
        q = q.filter(TrafficViolation.area_name.ilike(f"%{area}%"))
    total_rows = q.count()
    by_cat = (
        q.with_entities(
            TrafficViolation.violation_category,
            func.sum(TrafficViolation.violation_count),
            func.sum(TrafficViolation.fine_amount_inr),
        )
        .group_by(TrafficViolation.violation_category)
        .order_by(func.sum(TrafficViolation.violation_count).desc())
        .all()
    )
    by_area = (
        q.with_entities(
            TrafficViolation.area_name,
            func.sum(TrafficViolation.violation_count),
            TrafficViolation.geographic_precision,
        )
        .group_by(TrafficViolation.area_name, TrafficViolation.geographic_precision)
        .order_by(func.sum(TrafficViolation.violation_count).desc())
        .all()
    )
    # Also surface signal compliance inverse rates from Kaggle observations transparently
    compliance = (
        db.query(
            TrafficObservation.area_name,
            func.avg(TrafficObservation.traffic_signal_compliance),
        )
        .group_by(TrafficObservation.area_name)
        .order_by(func.avg(TrafficObservation.traffic_signal_compliance).asc())
        .all()
    )

    return {
        "uploaded_violation_records": total_rows,
        "opencity_status": "BLOCKED_CLOUDFLARE_USE_MANUAL_UPLOAD" if total_rows == 0 else "IMPORTED",
        "by_category": [{"category": x[0], "count": int(x[1] or 0), "fine_inr": float(x[2] or 0)} for x in by_cat],
        "by_area": [{"area_name": x[0], "count": int(x[1] or 0), "precision": x[2]} for x in by_area],
        "signal_compliance_baseline": [
            {
                "area_name": c[0],
                "avg_signal_compliance_pct": round(float(c[1] or 0), 2),
                "non_compliance_pct": round(100.0 - float(c[1] or 0), 2),
                "source": "Kaggle: Banglore_traffic_Dataset (Traffic Signal Compliance)",
            }
            for c in compliance
        ],
    }


@peak_hours_router.get("")
def get_peak_hour_analytics(area: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(TrafficObservation).filter(TrafficObservation.data_mode == "HISTORICAL")
    if area:
        q = q.filter(TrafficObservation.area_name.ilike(f"%{area}%"))
    rows = q.all()

    weekday_buckets: dict[int, list[TrafficObservation]] = {i: [] for i in range(7)}
    month_buckets: dict[str, list[TrafficObservation]] = {}
    road_peaks: dict[str, list[TrafficObservation]] = {}

    for r in rows:
        weekday_buckets[r.observed_date.weekday()].append(r)
        m_key = r.observed_date.strftime("%Y-%m")
        month_buckets.setdefault(m_key, []).append(r)
        road_peaks.setdefault(r.road_name, []).append(r)

    day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    weekday_stats = []
    for d_idx in range(7):
        grp = weekday_buckets[d_idx]
        if grp:
            weekday_stats.append(
                {
                    "day": day_names[d_idx],
                    "is_weekend": d_idx >= 5,
                    "avg_volume": int(round(sum(x.traffic_volume for x in grp) / len(grp))),
                    "avg_congestion": round(sum(x.congestion_level for x in grp) / len(grp), 2),
                    "avg_speed": round(sum(x.average_speed for x in grp) / len(grp), 2),
                    "observations": len(grp),
                }
            )

    weekday_grp = [r for r in rows if r.observed_date.weekday() < 5]
    weekend_grp = [r for r in rows if r.observed_date.weekday() >= 5]

    recurring_roads = []
    for r_name, grp in road_peaks.items():
        high_days = sum(1 for x in grp if x.congestion_level >= settings.threshold_severe)
        recurring_roads.append(
            {
                "road_name": r_name,
                "area_name": grp[0].area_name,
                "avg_volume": int(round(sum(x.traffic_volume for x in grp) / len(grp))),
                "avg_congestion": round(sum(x.congestion_level for x in grp) / len(grp), 2),
                "severe_congestion_days": high_days,
                "severe_frequency_pct": round((high_days / len(grp)) * 100.0, 1),
            }
        )
    recurring_roads.sort(key=lambda x: x["severe_frequency_pct"], reverse=True)

    return {
        "granularity_disclosure": "Kaggle Banglore_traffic_Dataset provides daily timestamps (YYYY-MM-DD) without sub-day hour-of-day columns; weekday/weekend/monthly/recurring peaks reflect exact dataset timestamps without synthetic hourly disaggregation. Upload an hourly CSV for morning vs evening hour curves.",
        "weekday_vs_weekend": {
            "weekday_avg_volume": int(round(sum(x.traffic_volume for x in weekday_grp) / len(weekday_grp))) if weekday_grp else 0,
            "weekday_avg_congestion": round(sum(x.congestion_level for x in weekday_grp) / len(weekday_grp), 2) if weekday_grp else 0,
            "weekend_avg_volume": int(round(sum(x.traffic_volume for x in weekend_grp) / len(weekend_grp))) if weekend_grp else 0,
            "weekend_avg_congestion": round(sum(x.congestion_level for x in weekend_grp) / len(weekend_grp), 2) if weekend_grp else 0,
        },
        "day_of_week_pattern": weekday_stats,
        "monthly_pattern": [
            {
                "month": m,
                "avg_volume": int(round(sum(x.traffic_volume for x in grp) / len(grp))),
                "avg_congestion": round(sum(x.congestion_level for x in grp) / len(grp), 2),
            }
            for m, grp in sorted(month_buckets.items())
        ],
        "recurring_high_congestion_roads": recurring_roads,
    }


@incidents_router.get("")
def list_incidents(
    status: Optional[str] = None,
    severity: Optional[str] = None,
    q: Optional[str] = None,
    mode: str = "HISTORICAL",
    limit: int = 100,
    db: Session = Depends(get_db),
):
    if mode.upper() == "SIMULATION":
        return {"mode": "SIMULATION", "items": generate_simulation_snapshot(db)["alerts"]}

    query = db.query(TrafficIncident)
    if status:
        query = query.filter(TrafficIncident.status == status.upper())
    if severity:
        query = query.filter(TrafficIncident.severity == severity.upper())
    if q:
        query = query.filter(
            TrafficIncident.title.ilike(f"%{q}%")
            | TrafficIncident.location.ilike(f"%{q}%")
            | TrafficIncident.event_type.ilike(f"%{q}%")
        )
    items = query.order_by(TrafficIncident.occurred_at.desc()).limit(min(limit, 250)).all()
    return {
        "mode": mode.upper(),
        "items": [
            {
                "id": i.id,
                "event_type": i.event_type,
                "title": i.title,
                "location": i.location,
                "area_name": i.area_name,
                "severity": i.severity,
                "source": i.source,
                "status": "HISTORICAL" if i.is_historical and i.status in ("HISTORICAL", "OPEN") else i.status,
                "data_mode": i.data_mode,
                "is_historical": i.is_historical,
                "lat": i.lat,
                "lon": i.lon,
                "occurred_at": i.occurred_at.isoformat() if i.occurred_at else None,
                "acknowledged_by": i.acknowledged_by,
                "resolved_by": i.resolved_by,
                "notes": i.notes,
            }
            for i in items
        ],
    }


@incidents_router.post("/{incident_id}/acknowledge")
def acknowledge_incident(
    incident_id: int,
    payload: IncidentActionRequest,
    request: Request,
    user=Depends(require_roles(ROLE_ADMINISTRATOR, ROLE_TRAFFIC_MANAGER, ROLE_OPERATIONS_STAFF)),
    db: Session = Depends(get_db),
):
    inc = db.query(TrafficIncident).filter(TrafficIncident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    inc.status = "ACKNOWLEDGED"
    inc.acknowledged_by = user.username
    if payload.notes:
        inc.notes = payload.notes
    db.commit()
    record_audit_log(db, user.username, "ACKNOWLEDGE_INCIDENT", f"incident:{inc.id}", {"title": inc.title}, request)
    return {"id": inc.id, "status": inc.status, "acknowledged_by": inc.acknowledged_by}


@incidents_router.post("/{incident_id}/resolve")
def resolve_incident(
    incident_id: int,
    payload: IncidentActionRequest,
    request: Request,
    user=Depends(require_roles(ROLE_ADMINISTRATOR, ROLE_TRAFFIC_MANAGER, ROLE_OPERATIONS_STAFF)),
    db: Session = Depends(get_db),
):
    inc = db.query(TrafficIncident).filter(TrafficIncident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    inc.status = "RESOLVED"
    inc.resolved_by = user.username
    if payload.notes:
        inc.notes = payload.notes
    db.commit()
    record_audit_log(db, user.username, "RESOLVE_INCIDENT", f"incident:{inc.id}", {"title": inc.title}, request)
    return {"id": inc.id, "status": inc.status, "resolved_by": inc.resolved_by}
