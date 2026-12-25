from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.analytics.traffic_analytics import generate_simulation_snapshot
from app.core.config import get_settings
from app.db.models import (
    AccidentHotspot,
    AccidentRecord,
    Area,
    City,
    Intersection,
    Road,
    TrafficIncident,
    TrafficObservation,
    TrafficSignal,
    TrafficViolation,
)
from app.db.session import get_db

cities_router = APIRouter(prefix="/api/cities", tags=["Cities & Locations"])
map_router = APIRouter(prefix="/api/map", tags=["Bengaluru Geospatial Map"])
roads_router = APIRouter(prefix="/api/roads", tags=["Bengaluru Roads"])
road_network_router = APIRouter(prefix="/api/road-network", tags=["Road Network Intelligence"])
settings = get_settings()


@cities_router.get("")
def list_cities(db: Session = Depends(get_db)):
    cities = db.query(City).all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "state": c.state,
            "country": c.country,
            "label": f"{c.name.upper()} | {c.state.upper()} | {c.country.upper()}",
            "center": {"lat": c.center_lat, "lon": c.center_lon},
            "default_zoom": c.default_zoom,
            "bounds": {
                "south": c.bbox_south,
                "west": c.bbox_west,
                "north": c.bbox_north,
                "east": c.bbox_east,
            },
            "is_locked_default": c.is_locked_default,
        }
        for c in cities
    ]


@cities_router.get("/locations")
def search_locations(q: Optional[str] = None, required_only: bool = False, db: Session = Depends(get_db)):
    query = db.query(Area)
    if required_only:
        query = query.filter(Area.is_required_landmark.is_(True))
    if q:
        query = query.filter(Area.name.ilike(f"%{q}%") | Area.canonical_name.ilike(f"%{q}%"))
    areas = query.order_by(Area.is_required_landmark.desc(), Area.name.asc()).all()
    return [
        {
            "id": a.id,
            "name": a.name,
            "canonical_name": a.canonical_name,
            "zone_type": a.zone_type,
            "lat": a.lat,
            "lon": a.lon,
            "osm_place_id": a.osm_place_id,
            "display_name": a.display_name,
            "is_required_landmark": a.is_required_landmark,
        }
        for a in areas
    ]


@map_router.get("/search")
def map_search(q: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    areas = (
        db.query(Area)
        .filter(Area.name.ilike(f"%{q}%") | Area.canonical_name.ilike(f"%{q}%"))
        .order_by(Area.is_required_landmark.desc())
        .limit(12)
        .all()
    )
    roads = (
        db.query(Road)
        .filter(Road.name.ilike(f"%{q}%"))
        .limit(12)
        .all()
    )
    results = [
        {
            "type": "location",
            "id": f"area-{a.id}",
            "name": a.name,
            "subtitle": a.display_name or "Bengaluru Verified OSM Location",
            "lat": a.lat,
            "lon": a.lon,
            "zoom": 14.0,
            "zone_type": a.zone_type,
        }
        for a in areas
    ]
    seen_road_names = set()
    for r in roads:
        if r.name in seen_road_names:
            continue
        seen_road_names.add(r.name)
        results.append(
            {
                "type": "road",
                "id": f"road-{r.id}",
                "road_id": r.id,
                "name": r.name,
                "subtitle": f"OSM {r.highway_class} road ({r.length_km} km)",
                "lat": r.center_lat,
                "lon": r.center_lon,
                "zoom": 14.5,
            }
        )
    return {"query": q, "city": "Bengaluru, Karnataka, India", "results": results}


@map_router.get("/layers")
def get_map_layers(
    mode: str = "HISTORICAL",
    area: Optional[str] = None,
    highway_class: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Return GeoJSON FeatureCollections for all real Bengaluru map layers."""
    mode = mode.upper()

    # 1. Road Network GeoJSON (Real OpenStreetMap Bengaluru ways)
    road_q = db.query(Road)
    if highway_class:
        road_q = road_q.filter(Road.highway_class == highway_class)
    if area:
        area_obj = db.query(Area).filter(Area.name.ilike(f"%{area}%")).first()
        if area_obj:
            road_q = road_q.filter(Road.area_id == area_obj.id)
    osm_roads = road_q.limit(900).all()

    # Build lookup of observed congestion per road name
    obs_by_road: dict[str, dict] = {}
    if mode == "SIMULATION":
        sim = generate_simulation_snapshot(db)
        for c in sim["corridors"]:
            obs_by_road[c["road_name"].lower()] = c
    elif mode == "HISTORICAL":
        agg_rows = (
            db.query(
                TrafficObservation.road_name,
                TrafficObservation.area_name,
                func.avg(TrafficObservation.traffic_volume),
                func.avg(TrafficObservation.average_speed),
                func.avg(TrafficObservation.congestion_level),
                func.avg(TrafficObservation.travel_time_index),
            )
            .group_by(TrafficObservation.road_name, TrafficObservation.area_name)
            .all()
        )
        for r in agg_rows:
            c_val = round(float(r[4] or 0), 1)
            obs_by_road[r[0].lower()] = {
                "road_name": r[0],
                "area_name": r[1],
                "traffic_volume": int(round(float(r[2] or 0))),
                "average_speed": round(float(r[3] or 0), 1),
                "congestion_level": c_val,
                "travel_time_index": round(float(r[5] or 1), 2),
            }

    road_features = []
    for r in osm_roads:
        if not r.geojson_coords or len(r.geojson_coords) < 2:
            continue
        matched = obs_by_road.get(r.name.lower())
        if not matched:
            for k, v in obs_by_road.items():
                if k in r.name.lower() or r.name.lower() in k:
                    matched = v
                    break
        cong = matched["congestion_level"] if matched else None
        color = "#347FFF"
        cat = "OSM_GEOMETRY_ONLY"
        if cong is not None:
            if cong >= settings.threshold_severe:
                color, cat = "#FF405F", "RED"
            elif cong >= settings.threshold_heavy:
                color, cat = "#FF8B3D", "ORANGE"
            elif cong >= settings.threshold_moderate:
                color, cat = "#FFC247", "YELLOW"
            else:
                color, cat = "#42E879", "GREEN"

        road_features.append(
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": r.geojson_coords},
                "properties": {
                    "id": r.id,
                    "osm_way_id": r.osm_way_id,
                    "name": r.name,
                    "highway_class": r.highway_class,
                    "length_km": r.length_km,
                    "lanes": r.lanes,
                    "maxspeed_kph": r.maxspeed_kph,
                    "degree_centrality": r.degree_centrality,
                    "betweenness_centrality": r.betweenness_centrality,
                    "center_lat": r.center_lat,
                    "center_lon": r.center_lon,
                    "congestion_level": cong,
                    "average_speed": matched["average_speed"] if matched else None,
                    "traffic_volume": matched["traffic_volume"] if matched else None,
                    "congestion_category": cat,
                    "stroke_color": color,
                    "source": r.source,
                },
            }
        )

    # 2. Corridor Monitoring Points (Traffic Density / Congestion Points)
    monitoring_features = []
    if mode != "LIVE":
        # Either historical corridors or simulation corridors
        if mode == "SIMULATION":
            corr_list = generate_simulation_snapshot(db)["corridors"]
        else:
            corr_rows = (
                db.query(
                    TrafficObservation.road_name,
                    TrafficObservation.area_name,
                    func.avg(TrafficObservation.traffic_volume),
                    func.avg(TrafficObservation.average_speed),
                    func.avg(TrafficObservation.congestion_level),
                    func.avg(TrafficObservation.travel_time_index),
                    func.avg(TrafficObservation.lat),
                    func.avg(TrafficObservation.lon),
                    func.sum(TrafficObservation.incident_reports),
                )
                .group_by(TrafficObservation.road_name, TrafficObservation.area_name)
                .all()
            )
            corr_list = [
                {
                    "road_name": x[0],
                    "area_name": x[1],
                    "traffic_volume": int(round(float(x[2] or 0))),
                    "average_speed": round(float(x[3] or 0), 1),
                    "congestion_level": round(float(x[4] or 0), 1),
                    "travel_time_index": round(float(x[5] or 1), 2),
                    "lat": float(x[6] or settings.default_lat),
                    "lon": float(x[7] or settings.default_lon),
                    "incident_reports": int(x[8] or 0),
                    "data_mode": "HISTORICAL",
                    "source": "Kaggle: Banglore_traffic_Dataset",
                }
                for x in corr_rows
            ]

        for c in corr_list:
            if area and area.lower() not in c["area_name"].lower() and area.lower() not in c["road_name"].lower():
                continue
            clvl = c["congestion_level"]
            col = "#42E879"
            if clvl >= settings.threshold_severe:
                col = "#FF405F"
            elif clvl >= settings.threshold_heavy:
                col = "#FF8B3D"
            elif clvl >= settings.threshold_moderate:
                col = "#FFC247"
            monitoring_features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [c["lon"], c["lat"]]},
                    "properties": {**c, "color": col},
                }
            )

    # 3. Traffic Signals (Real OSM nodes + any uploaded BTP signals)
    signals = db.query(TrafficSignal).limit(350).all()
    signal_features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [s.lon, s.lat]},
            "properties": {
                "id": s.id,
                "name": s.intersection_name,
                "osm_node_id": s.osm_node_id,
                "signal_type": s.signal_type,
                "attributes": s.attributes_json,
                "source": s.source,
                "last_updated": s.last_updated.isoformat() if s.last_updated else None,
            },
        }
        for s in signals
    ]

    # 4. Important Intersections
    intersections = db.query(Intersection).order_by(Intersection.degree.desc()).limit(250).all()
    intersection_features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [i.lon, i.lat]},
            "properties": {
                "id": i.id,
                "name": i.name,
                "degree": i.degree,
                "degree_centrality": i.degree_centrality,
                "betweenness_centrality": i.betweenness_centrality,
                "source": i.source,
            },
        }
        for i in intersections
    ]

    # 5. Accident Hotspots
    hotspots = db.query(AccidentHotspot).all()
    hotspot_features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [h.center_lon, h.center_lat]},
            "properties": {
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
                "data_period": h.data_period,
                "source": h.source,
            },
        }
        for h in hotspots
    ]

    # 6. Traffic Violations (area-level points only where uploaded)
    viol_rows = (
        db.query(
            TrafficViolation.area_name,
            func.sum(TrafficViolation.violation_count),
            func.avg(TrafficViolation.lat),
            func.avg(TrafficViolation.lon),
            TrafficViolation.geographic_precision,
            TrafficViolation.source,
        )
        .filter(TrafficViolation.lat.isnot(None))
        .group_by(TrafficViolation.area_name, TrafficViolation.geographic_precision, TrafficViolation.source)
        .all()
    )
    violation_features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [float(v[3]), float(v[2])]},
            "properties": {
                "area_name": v[0],
                "total_violations": int(v[1] or 0),
                "geographic_precision": v[4],
                "source": v[5],
            },
        }
        for v in viol_rows
    ]

    # 7. Incidents / Alarms markers
    if mode == "SIMULATION":
        inc_list = generate_simulation_snapshot(db)["alerts"]
    elif mode == "LIVE":
        inc_list = []
    else:
        inc_rows = db.query(TrafficIncident).order_by(TrafficIncident.occurred_at.desc()).limit(40).all()
        inc_list = [
            {
                "id": inc.id,
                "event_type": inc.event_type,
                "title": inc.title,
                "location": inc.location,
                "area_name": inc.area_name,
                "severity": inc.severity,
                "source": inc.source,
                "status": "HISTORICAL" if inc.is_historical else inc.status,
                "is_historical": inc.is_historical,
                "lat": inc.lat,
                "lon": inc.lon,
                "occurred_at": inc.occurred_at.isoformat() if inc.occurred_at else None,
            }
            for inc in inc_rows
            if inc.lat is not None and inc.lon is not None
        ]
    incident_features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [i["lon"], i["lat"]]},
            "properties": i,
        }
        for i in inc_list
    ]

    supported_layers = {
        "road_network": len(road_features) > 0,
        "traffic_density": len(monitoring_features) > 0,
        "congestion_heatmap": len(monitoring_features) > 0,
        "accident_hotspots": len(hotspot_features) > 0,
        "traffic_signals": len(signal_features) > 0,
        "traffic_violations": len(violation_features) > 0,
        "intersections": len(intersection_features) > 0,
        "traffic_incidents": len(incident_features) > 0,
    }

    return {
        "city": "BENGALURU | KARNATAKA | INDIA",
        "mode": mode,
        "center": {"lat": settings.default_lat, "lon": settings.default_lon, "zoom": settings.default_zoom},
        "bounds": {
            "south": settings.bbox_south,
            "west": settings.bbox_west,
            "north": settings.bbox_north,
            "east": settings.bbox_east,
        },
        "supported_layers": supported_layers,
        "layers": {
            "road_network": {"type": "FeatureCollection", "features": road_features},
            "monitoring_points": {"type": "FeatureCollection", "features": monitoring_features},
            "traffic_signals": {"type": "FeatureCollection", "features": signal_features},
            "intersections": {"type": "FeatureCollection", "features": intersection_features},
            "accident_hotspots": {"type": "FeatureCollection", "features": hotspot_features},
            "traffic_violations": {"type": "FeatureCollection", "features": violation_features},
            "traffic_incidents": {"type": "FeatureCollection", "features": incident_features},
        },
    }


@roads_router.get("")
def list_roads(
    q: Optional[str] = None,
    highway_class: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    query = db.query(Road)
    if q:
        query = query.filter(Road.name.ilike(f"%{q}%"))
    if highway_class:
        query = query.filter(Road.highway_class == highway_class)
    total = query.count()
    items = query.order_by(Road.betweenness_centrality.desc()).offset(offset).limit(min(limit, 300)).all()
    return {
        "total": total,
        "items": [
            {
                "id": r.id,
                "name": r.name,
                "osm_way_id": r.osm_way_id,
                "highway_class": r.highway_class,
                "length_km": r.length_km,
                "lanes": r.lanes,
                "maxspeed_kph": r.maxspeed_kph,
                "center_lat": r.center_lat,
                "center_lon": r.center_lon,
                "degree_centrality": r.degree_centrality,
                "betweenness_centrality": r.betweenness_centrality,
                "source": r.source,
            }
            for r in items
        ],
    }


@roads_router.get("/{road_id}")
def get_road_detail(road_id: int, db: Session = Depends(get_db)):
    road = db.query(Road).filter(Road.id == road_id).first()
    if not road:
        raise HTTPException(status_code=404, detail="Road not found")
    obs = (
        db.query(TrafficObservation)
        .filter(TrafficObservation.road_name.ilike(f"%{road.name}%"))
        .order_by(TrafficObservation.observed_date.desc())
        .limit(30)
        .all()
    )
    avg_spd = round(sum(o.average_speed for o in obs) / len(obs), 2) if obs else None
    avg_vol = int(round(sum(o.traffic_volume for o in obs) / len(obs))) if obs else None
    avg_cong = round(sum(o.congestion_level for o in obs) / len(obs), 2) if obs else None
    return {
        "id": road.id,
        "name": road.name,
        "osm_way_id": road.osm_way_id,
        "highway_class": road.highway_class,
        "length_km": road.length_km,
        "lanes": road.lanes,
        "maxspeed_kph": road.maxspeed_kph,
        "center": {"lat": road.center_lat, "lon": road.center_lon},
        "degree_centrality": road.degree_centrality,
        "betweenness_centrality": road.betweenness_centrality,
        "source": road.source,
        "observations_count": len(obs),
        "average_speed_kph": avg_spd,
        "traffic_volume": avg_vol,
        "congestion_score": avg_cong,
        "last_data_update": str(obs[0].observed_date) if obs else "OSM Geometry Only",
        "historical_trend": [
            {
                "date": str(o.observed_date),
                "volume": o.traffic_volume,
                "speed": round(o.average_speed, 1),
                "congestion": round(o.congestion_level, 1),
            }
            for o in reversed(obs)
        ],
    }


@road_network_router.get("")
def road_network_intelligence(db: Session = Depends(get_db)):
    roads = db.query(Road).all()
    intersections = db.query(Intersection).all()
    signals_cnt = db.query(TrafficSignal).count()

    total_length_km = round(sum(r.length_km for r in roads), 2)
    class_dist: dict[str, dict] = {}
    for r in roads:
        c = class_dist.setdefault(r.highway_class, {"class": r.highway_class, "count": 0, "length_km": 0.0})
        c["count"] += 1
        c["length_km"] = round(c["length_km"] + r.length_km, 2)

    top_central_roads = sorted(roads, key=lambda x: x.betweenness_centrality or 0.0, reverse=True)[:15]
    top_intersections = sorted(intersections, key=lambda x: x.degree, reverse=True)[:15]
    bbox_area_km2 = 45.0 * 40.0  # approximate metropolitan query window

    return {
        "city": "Bengaluru, Karnataka, India",
        "source": "OpenStreetMap + NetworkX Graph Analysis",
        "disclaimer": "Network centrality measures structural topology and connectivity; it does NOT equal real-world traffic congestion.",
        "summary": {
            "total_roads": len(roads),
            "total_length_km": total_length_km,
            "total_intersections": len(intersections),
            "traffic_signals_mapped": signals_cnt,
            "intersection_density_per_km2": round(len(intersections) / bbox_area_km2, 3),
        },
        "road_classification_distribution": sorted(class_dist.values(), key=lambda x: x["length_km"], reverse=True),
        "top_betweenness_roads": [
            {
                "id": r.id,
                "name": r.name,
                "highway_class": r.highway_class,
                "length_km": r.length_km,
                "degree_centrality": r.degree_centrality,
                "betweenness_centrality": r.betweenness_centrality,
                "center_lat": r.center_lat,
                "center_lon": r.center_lon,
            }
            for r in top_central_roads
        ],
        "important_intersections": [
            {
                "id": i.id,
                "name": i.name,
                "degree": i.degree,
                "degree_centrality": i.degree_centrality,
                "betweenness_centrality": i.betweenness_centrality,
                "lat": i.lat,
                "lon": i.lon,
            }
            for i in top_intersections
        ],
    }
