from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import httpx
import networkx as nx
from shapely.geometry import LineString, Point
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Area, City, DataSourceConfiguration, Intersection, Road, RoadSegment, TrafficSignal

settings = get_settings()

REQUIRED_BENGALURU_LOCATIONS: list[dict[str, str]] = [
    {"name": "MG Road", "query": "Mahatma Gandhi Road, Bengaluru, Karnataka, India", "zone_type": "corridor"},
    {"name": "Trinity Circle", "query": "Trinity Circle, Bengaluru, Karnataka, India", "zone_type": "junction"},
    {"name": "Brigade Road", "query": "Brigade Road, Bengaluru, Karnataka, India", "zone_type": "corridor"},
    {"name": "Cubbon Park", "query": "Cubbon Park, Bengaluru, Karnataka, India", "zone_type": "landmark"},
    {"name": "Majestic", "query": "Majestic Kempegowda Bus Station, Bengaluru, Karnataka, India", "zone_type": "transit_hub"},
    {"name": "KR Market", "query": "KR Market, Bengaluru, Karnataka, India", "zone_type": "market_hub"},
    {"name": "Silk Board Junction", "query": "Silk Board Junction, Bengaluru, Karnataka, India", "zone_type": "junction"},
    {"name": "Electronic City", "query": "Electronic City, Bengaluru, Karnataka, India", "zone_type": "it_corridor"},
    {"name": "Koramangala", "query": "Koramangala, Bengaluru, Karnataka, India", "zone_type": "locality"},
    {"name": "HSR Layout", "query": "HSR Layout, Bengaluru, Karnataka, India", "zone_type": "locality"},
    {"name": "Indiranagar", "query": "Indiranagar, Bengaluru, Karnataka, India", "zone_type": "locality"},
    {"name": "Whitefield", "query": "Whitefield, Bengaluru, Karnataka, India", "zone_type": "it_corridor"},
    {"name": "Marathahalli", "query": "Marathahalli, Bengaluru, Karnataka, India", "zone_type": "junction"},
    {"name": "Bellandur", "query": "Bellandur, Bengaluru, Karnataka, India", "zone_type": "locality"},
    {"name": "Outer Ring Road", "query": "Outer Ring Road, Bengaluru, Karnataka, India", "zone_type": "ring_road"},
    {"name": "Hebbal", "query": "Hebbal, Bengaluru, Karnataka, India", "zone_type": "junction"},
    {"name": "Yeshwanthpur", "query": "Yeshwanthpur, Bengaluru, Karnataka, India", "zone_type": "transit_hub"},
    {"name": "KR Puram", "query": "Krishnarajapura, Bengaluru, Karnataka, India", "zone_type": "junction"},
    {"name": "Banashankari", "query": "Banashankari, Bengaluru, Karnataka, India", "zone_type": "locality"},
    {"name": "Jayanagar", "query": "Jayanagar, Bengaluru, Karnataka, India", "zone_type": "locality"},
    {"name": "Rajajinagar", "query": "Rajajinagar, Bengaluru, Karnataka, India", "zone_type": "locality"},
    {"name": "Vijayanagar", "query": "Vijayanagar, Bengaluru, Karnataka, India", "zone_type": "locality"},
    {"name": "Kempegowda International Airport", "query": "Kempegowda International Airport, Bengaluru, Karnataka, India", "zone_type": "airport"},
]

KAGGLE_EXTRA_LOCATIONS: list[dict[str, str]] = [
    {"name": "M.G. Road", "query": "Mahatma Gandhi Road, Bengaluru, Karnataka, India", "zone_type": "area"},
    {"name": "100 Feet Road", "query": "100 Feet Road, Indiranagar, Bengaluru, Karnataka, India", "zone_type": "road"},
    {"name": "Anil Kumble Circle", "query": "Anil Kumble Circle, Bengaluru, Karnataka, India", "zone_type": "junction"},
    {"name": "Ballari Road", "query": "Bellary Road, Bengaluru, Karnataka, India", "zone_type": "corridor"},
    {"name": "CMH Road", "query": "CMH Road, Indiranagar, Bengaluru, Karnataka, India", "zone_type": "road"},
    {"name": "Hebbal Flyover", "query": "Hebbal Flyover, Bengaluru, Karnataka, India", "zone_type": "junction"},
    {"name": "Hosur Road", "query": "Hosur Road, Bengaluru, Karnataka, India", "zone_type": "corridor"},
    {"name": "ITPL Main Road", "query": "ITPL Main Road, Whitefield, Bengaluru", "zone_type": "corridor"},
    {"name": "Jayanagar 4th Block", "query": "Jayanagar 4th Block, Bengaluru, Karnataka, India", "zone_type": "locality"},
    {"name": "Marathahalli Bridge", "query": "Marathahalli Bridge, Bengaluru, Karnataka, India", "zone_type": "junction"},
    {"name": "Sarjapur Road", "query": "Sarjapur Road, Bengaluru, Karnataka, India", "zone_type": "corridor"},
    {"name": "Sony World Junction", "query": "Sony World, Koramangala, Bengaluru", "zone_type": "junction"},
    {"name": "South End Circle", "query": "South End Circle, Bengaluru", "zone_type": "junction"},
    {"name": "Tumkur Road", "query": "Tumakuru Road, Yeshwanthpur, Bengaluru", "zone_type": "corridor"},
    {"name": "Yeshwanthpur Circle", "query": "Yeshwantpur Circle, Bengaluru", "zone_type": "junction"},
]

OVERPASS_ENDPOINTS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "NagaraX-TrafficIQ-Bengaluru/1.0 (SmartCityCommandCenter)"


def is_within_bengaluru_bounds(lat: float, lon: float) -> bool:
    return (
        settings.bbox_south - 0.05 <= lat <= settings.bbox_north + 0.08
        and settings.bbox_west - 0.05 <= lon <= settings.bbox_east + 0.05
    )


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def polyline_length_km(coords: list[list[float]]) -> float:
    total = 0.0
    for i in range(len(coords) - 1):
        lon1, lat1 = coords[i]
        lon2, lat2 = coords[i + 1]
        total += haversine_km(lat1, lon1, lat2, lon2)
    return round(total, 4)


def _fetch_nominatim_single(client: httpx.Client, query: str) -> Optional[dict[str, Any]]:
    params = {
        "q": query,
        "format": "jsonv2",
        "limit": 3,
        "countrycodes": "in",
        "viewbox": f"{settings.bbox_west},{settings.bbox_north},{settings.bbox_east},{settings.bbox_south}",
        "bounded": 0,
    }
    resp = client.get(NOMINATIM_URL, params=params)
    resp.raise_for_status()
    items = resp.json()
    for item in items:
        lat = float(item["lat"])
        lon = float(item["lon"])
        if is_within_bengaluru_bounds(lat, lon):
            return {
                "lat": lat,
                "lon": lon,
                "osm_place_id": str(item.get("place_id", "")),
                "display_name": item.get("display_name", query),
                "osm_type": item.get("osm_type"),
                "osm_id": item.get("osm_id"),
            }
    return None


def sync_verified_bengaluru_locations(db: Session, city: City, force_refresh: bool = False) -> dict[str, Any]:
    """
    Resolve all required Bengaluru landmarks and Kaggle dataset roads/areas from OpenStreetMap Nominatim
    and persist them into the database and cached raw JSON. Never invents coordinates.
    """
    cache_path = settings.raw_dir / "osm_bengaluru_locations.json"
    cached: dict[str, dict[str, Any]] = {}
    if cache_path.exists() and not force_refresh:
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            cached = {}

    all_targets = REQUIRED_BENGALURU_LOCATIONS + KAGGLE_EXTRA_LOCATIONS
    required_names = {x["name"] for x in REQUIRED_BENGALURU_LOCATIONS}
    resolved_count = 0
    errors: list[dict[str, str]] = []

    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=20.0) as client:
        for item in all_targets:
            name = item["name"]
            info = cached.get(name)
            if not info or force_refresh:
                try:
                    info = _fetch_nominatim_single(client, item["query"])
                    if info:
                        cached[name] = info
                    else:
                        errors.append({"name": name, "error": "No Nominatim result within Bengaluru bounds"})
                    time.sleep(0.35)
                except Exception as exc:
                    errors.append({"name": name, "error": str(exc)})
                    continue

            if not info:
                continue

            existing = db.query(Area).filter(Area.name == name).first()
            pt_wkt = Point(info["lon"], info["lat"]).wkt
            canonical = name.replace("M.G. Road", "MG Road")
            if existing:
                existing.lat = info["lat"]
                existing.lon = info["lon"]
                existing.osm_place_id = info.get("osm_place_id")
                existing.display_name = info.get("display_name")
                existing.geom = pt_wkt
                existing.is_required_landmark = name in required_names
            else:
                db.add(
                    Area(
                        city_id=city.id,
                        name=name,
                        canonical_name=canonical,
                        zone_type=item["zone_type"],
                        lat=info["lat"],
                        lon=info["lon"],
                        osm_place_id=info.get("osm_place_id"),
                        display_name=info.get("display_name"),
                        geom=pt_wkt,
                        is_required_landmark=name in required_names,
                    )
                )
            resolved_count += 1

    cache_path.write_text(json.dumps(cached, indent=2), encoding="utf-8")
    db.commit()
    return {"resolved": resolved_count, "total_targets": len(all_targets), "errors": errors, "cache_path": str(cache_path)}


def _query_overpass(query: str, timeout: float = 45.0) -> tuple[dict[str, Any], str]:
    last_err = ""
    for endpoint in OVERPASS_ENDPOINTS:
        try:
            with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=timeout) as client:
                resp = client.post(endpoint, data={"data": query})
                resp.raise_for_status()
                return resp.json(), endpoint
        except Exception as exc:
            last_err = f"{endpoint}: {exc}"
    raise RuntimeError(f"All Overpass endpoints failed. Last error: {last_err}")


def sync_osm_road_network_and_signals(db: Session, city: City, force_refresh: bool = False) -> dict[str, Any]:
    """
    Fetch real Bengaluru arterial/primary/secondary roads and traffic signals from OpenStreetMap Overpass API,
    build a NetworkX graph to compute degree & betweenness centrality, and store Roads, RoadSegments,
    Intersections, and TrafficSignals in the database.
    """
    roads_cache = settings.raw_dir / "osm_bengaluru_roads.json"
    signals_cache = settings.raw_dir / "osm_bengaluru_signals.json"
    used_endpoint = "cached-osm-file"

    if roads_cache.exists() and not force_refresh:
        roads_payload = json.loads(roads_cache.read_text(encoding="utf-8"))
    else:
        # Real Bengaluru urban road network split into two fast reliable Overpass queries
        primary_query = (
            "[out:json][timeout:35];"
            'way["highway"~"^(motorway|trunk|primary)$"]["name"]'
            "(12.83,77.48,13.21,77.77);"
            "out geom 650;"
        )
        secondary_query = (
            "[out:json][timeout:35];"
            'way["highway"="secondary"]["name"]'
            "(12.88,77.52,13.06,77.74);"
            "out geom 450;"
        )
        p1, used_endpoint = _query_overpass(primary_query, timeout=45.0)
        try:
            p2, _ = _query_overpass(secondary_query, timeout=45.0)
            sec_els = p2.get("elements", [])
        except Exception:
            sec_els = []
        roads_payload = {"elements": p1.get("elements", []) + sec_els}
        roads_cache.write_text(json.dumps(roads_payload), encoding="utf-8")

    if signals_cache.exists() and not force_refresh:
        signals_payload = json.loads(signals_cache.read_text(encoding="utf-8"))
    else:
        signal_query = (
            "[out:json][timeout:35];"
            'node["highway"="traffic_signals"](12.84,77.48,13.12,77.76);'
            "out body 500;"
        )
        signals_payload, _ = _query_overpass(signal_query, timeout=45.0)
        signals_cache.write_text(json.dumps(signals_payload), encoding="utf-8")

    elements = [el for el in roads_payload.get("elements", []) if el.get("type") == "way" and el.get("geometry")]
    if not elements:
        raise RuntimeError("No OSM road geometry elements returned for Bengaluru.")

    # Clear previous OSM network tables cleanly before re-importing verified ways
    db.query(RoadSegment).delete()
    db.query(Road).delete()
    db.query(Intersection).delete()
    db.query(TrafficSignal).delete()
    db.flush()

    # Build NetworkX undirected graph from real OSM start/end/intermediate coordinates
    graph = nx.Graph()
    node_coords: dict[str, tuple[float, float]] = {}
    node_road_names: dict[str, set[str]] = {}

    parsed_ways: list[dict[str, Any]] = []
    for el in elements:
        tags = el.get("tags", {})
        name = tags.get("name") or f"Unnamed OSM Road {el['id']}"
        geom_pts = el["geometry"]
        if len(geom_pts) < 2:
            continue
        coords = [[float(p["lon"]), float(p["lat"])] for p in geom_pts if is_within_bengaluru_bounds(float(p["lat"]), float(p["lon"]))]
        if len(coords) < 2:
            continue

        length_km = polyline_length_km(coords)
        lanes_raw = tags.get("lanes")
        lanes = int(str(lanes_raw).split(";")[0]) if lanes_raw and str(lanes_raw).split(";")[0].isdigit() else None
        maxspeed_raw = tags.get("maxspeed")
        maxspeed = None
        if maxspeed_raw:
            digits = "".join(ch for ch in str(maxspeed_raw).split(";")[0] if ch.isdigit())
            if digits:
                maxspeed = float(digits)

        mid = coords[len(coords) // 2]
        parsed_ways.append(
            {
                "osm_way_id": int(el["id"]),
                "name": name,
                "highway_class": tags.get("highway", "primary"),
                "lanes": lanes,
                "maxspeed_kph": maxspeed,
                "oneway": tags.get("oneway", "no") in ("yes", "1", "true"),
                "coords": coords,
                "length_km": length_km,
                "center_lon": mid[0],
                "center_lat": mid[1],
            }
        )

        # Add nodes rounded to ~11m precision to merge shared OSM intersections reliably
        prev_key = None
        for lon, lat in coords:
            key = f"{round(lat, 4)},{round(lon, 4)}"
            node_coords[key] = (lat, lon)
            node_road_names.setdefault(key, set()).add(name)
            if prev_key and prev_key != key:
                dist = haversine_km(node_coords[prev_key][0], node_coords[prev_key][1], lat, lon)
                graph.add_edge(prev_key, key, weight=max(dist, 0.01), road_name=name)
            prev_key = key

    deg_cent = nx.degree_centrality(graph) if graph.number_of_nodes() > 0 else {}
    # Approximate betweenness on k=min(120, n) for crisp fast execution while keeping exact topology
    k_sample = min(120, graph.number_of_nodes()) if graph.number_of_nodes() > 2 else None
    betw_cent = nx.betweenness_centrality(graph, k=k_sample, weight="weight", seed=42) if k_sample else {}

    area_rows = db.query(Area).all()

    def _nearest_area_id(lat: float, lon: float) -> Optional[int]:
        if not area_rows:
            return None
        best = min(area_rows, key=lambda a: (a.lat - lat) ** 2 + (a.lon - lon) ** 2)
        return best.id

    road_count = 0
    segment_count = 0
    for way in parsed_ways:
        coords = way["coords"]
        start_key = f"{round(coords[0][1], 4)},{round(coords[0][0], 4)}"
        end_key = f"{round(coords[-1][1], 4)},{round(coords[-1][0], 4)}"
        avg_deg = round((deg_cent.get(start_key, 0.0) + deg_cent.get(end_key, 0.0)) / 2.0, 6)
        avg_betw = round((betw_cent.get(start_key, 0.0) + betw_cent.get(end_key, 0.0)) / 2.0, 6)
        line_wkt = LineString(coords).wkt
        area_id = _nearest_area_id(way["center_lat"], way["center_lon"])

        road = Road(
            city_id=city.id,
            area_id=area_id,
            name=way["name"],
            osm_way_id=way["osm_way_id"],
            highway_class=way["highway_class"],
            length_km=way["length_km"],
            lanes=way["lanes"],
            maxspeed_kph=way["maxspeed_kph"],
            oneway=way["oneway"],
            center_lat=way["center_lat"],
            center_lon=way["center_lon"],
            geojson_coords=coords,
            geom=line_wkt,
            degree_centrality=avg_deg,
            betweenness_centrality=avg_betw,
            source="OpenStreetMap (Overpass API)",
        )
        db.add(road)
        db.flush()
        road_count += 1

        seg = RoadSegment(
            road_id=road.id,
            osm_way_id=way["osm_way_id"],
            segment_name=f"{way['name']} (#{way['osm_way_id']})",
            highway_class=way["highway_class"],
            length_m=round(way["length_km"] * 1000.0, 2),
            start_lat=coords[0][1],
            start_lon=coords[0][0],
            end_lat=coords[-1][1],
            end_lon=coords[-1][0],
            geojson_coords=coords,
            geom=line_wkt,
        )
        db.add(seg)
        segment_count += 1

    # Save major intersections (degree >= 3 or multi-road junctions)
    inter_count = 0
    for key, deg in graph.degree():
        road_names = sorted(node_road_names.get(key, set()))
        if deg >= 3 or len(road_names) >= 2:
            lat, lon = node_coords[key]
            label = " / ".join(road_names[:2]) if road_names else f"Bengaluru Junction ({lat:.4f}, {lon:.4f})"
            db.add(
                Intersection(
                    city_id=city.id,
                    area_id=_nearest_area_id(lat, lon),
                    name=label[:195],
                    lat=lat,
                    lon=lon,
                    degree=int(deg),
                    degree_centrality=round(deg_cent.get(key, 0.0), 6),
                    betweenness_centrality=round(betw_cent.get(key, 0.0), 6),
                    geom=Point(lon, lat).wkt,
                    source="OpenStreetMap Topology",
                )
            )
            inter_count += 1
            if inter_count >= 350:
                break

    # Save real OSM traffic signals
    signal_elements = [
        el for el in signals_payload.get("elements", [])
        if el.get("type") == "node" and is_within_bengaluru_bounds(float(el["lat"]), float(el["lon"]))
    ]
    signal_count = 0
    for idx, sig in enumerate(signal_elements[:350], start=1):
        lat = float(sig["lat"])
        lon = float(sig["lon"])
        tags = sig.get("tags", {})
        nearest = min(area_rows, key=lambda a: (a.lat - lat) ** 2 + (a.lon - lon) ** 2) if area_rows else None
        sig_name = tags.get("name") or (
            f"{nearest.canonical_name} Signal #{idx}" if nearest else f"Bengaluru OSM Signal #{sig['id']}"
        )
        db.add(
            TrafficSignal(
                city_id=city.id,
                area_id=nearest.id if nearest else None,
                intersection_name=sig_name[:195],
                osm_node_id=int(sig["id"]),
                lat=lat,
                lon=lon,
                signal_type=tags.get("traffic_signals", "signal"),
                attributes_json={
                    "crossing": tags.get("crossing"),
                    "button_operated": tags.get("button_operated"),
                    "traffic_signals:direction": tags.get("traffic_signals:direction"),
                    "osm_tags": tags,
                    "live_state_note": "OSM static signal node only; live signal phase/CCTV not provided by OpenStreetMap.",
                },
                geom=Point(lon, lat).wkt,
                source="OpenStreetMap (highway=traffic_signals)",
            )
        )
        signal_count += 1

    # Update DataSourceConfiguration status
    ds_osm = db.query(DataSourceConfiguration).filter(DataSourceConfiguration.source_key == "openstreetmap").first()
    if ds_osm:
        ds_osm.status = "CONNECTED"
        ds_osm.status_reason = f"Imported {road_count} roads, {inter_count} intersections, {signal_count} traffic signals via {used_endpoint}"
        ds_osm.last_checked_at = datetime.now(timezone.utc)

    db.commit()
    return {
        "roads_imported": road_count,
        "segments_imported": segment_count,
        "intersections_imported": inter_count,
        "signals_imported": signal_count,
        "graph_nodes": graph.number_of_nodes(),
        "graph_edges": graph.number_of_edges(),
        "endpoint": used_endpoint,
    }
