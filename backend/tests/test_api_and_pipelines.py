import io
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient
from app.main import app
from app.db.session import SessionLocal
from app.db.init_db import init_database
from app.ingestion.osm_service import REQUIRED_BENGALURU_LOCATIONS, is_within_bengaluru_bounds
from app.ingestion.data_pipeline import classify_congestion

client = TestClient(app)


def test_health_and_locked_bengaluru_city():
    db = SessionLocal()
    init_database(db)
    db.close()

    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "HEALTHY"
    assert "Bengaluru" in body["city"]

    rc = client.get("/api/cities")
    assert rc.status_code == 200
    blr = rc.json()[0]
    assert blr["name"] == "Bengaluru"
    assert blr["is_locked_default"] is True
    assert abs(blr["center"]["lat"] - 12.9716) < 0.01
    assert abs(blr["center"]["lon"] - 77.5946) < 0.01


def test_required_bengaluru_locations_searchable():
    for loc in REQUIRED_BENGALURU_LOCATIONS:
        r = client.get(f"/api/map/search?q={loc['name']}")
        assert r.status_code == 200
        results = r.json()["results"]
        assert len(results) >= 1, f"Required location not found in search: {loc['name']}"
        first = results[0]
        assert is_within_bengaluru_bounds(first["lat"], first["lon"]), f"Out of bounds: {loc['name']}"


def test_geospatial_bounds_and_osm_layers():
    assert not is_within_bengaluru_bounds(28.6139, 77.2090)
    assert not is_within_bengaluru_bounds(40.7128, -74.0060)
    assert classify_congestion(20.0) == "GREEN"
    assert classify_congestion(45.0) == "YELLOW"
    assert classify_congestion(75.0) == "ORANGE"
    assert classify_congestion(92.0) == "RED"

    r = client.get("/api/map/layers?mode=HISTORICAL")
    assert r.status_code == 200
    data = r.json()
    assert len(data["layers"]["road_network"]["features"]) >= 500
    assert len(data["layers"]["traffic_signals"]["features"]) >= 100
    assert len(data["layers"]["accident_hotspots"]["features"]) >= 1


def test_real_kaggle_import_and_operating_modes():
    hist = client.get("/api/dashboard?mode=HISTORICAL")
    assert hist.status_code == 200
    hbody = hist.json()
    assert hbody["mode"] == "HISTORICAL"
    assert hbody["is_simulated"] is False
    assert hbody["data_period"]["record_count"] == 8936
    assert hbody["data_period"]["start"] == "2022-01-01"
    assert hbody["data_period"]["end"] == "2024-08-09"

    live = client.get("/api/dashboard?mode=LIVE")
    assert live.status_code == 200
    assert live.json()["mode"] == "LIVE"
    assert live.json()["is_simulated"] is False

    sim = client.get("/api/dashboard?mode=SIMULATION")
    assert sim.status_code == 200
    assert sim.json()["mode"] == "SIMULATION"
    assert sim.json()["is_simulated"] is True
    assert "SIMULATION" in sim.json()["banner"]


def test_auth_rbac_and_data_sources_and_upload():
    assert client.get("/api/auth/users").status_code == 401

    op_login = client.post("/api/auth/login", json={"username": "operator", "password": "Operator@TrafficIQ2026"})
    assert op_login.status_code == 200
    op_tok = op_login.json()["access_token"]
    assert client.get("/api/auth/users", headers={"Authorization": f"Bearer {op_tok}"}).status_code == 403

    adm_login = client.post("/api/auth/login", json={"username": "admin", "password": "Admin@TrafficIQ2026"})
    assert adm_login.status_code == 200
    adm_tok = adm_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {adm_tok}"}
    assert len(client.get("/api/auth/users", headers=headers).json()) >= 4

    # Test CSV preview + upload with invalid & valid Bengaluru coordinates
    csv_bytes = (
        "area,location,latitude,longitude,date,severity\n"
        "Koramangala,Silk Board Junction,12.9177,77.6238,2024-06-15,SEVERE\n"
        "OutOfBounds,BadPoint,51.5074,-0.1278,2024-06-16,MINOR\n"
    ).encode("utf-8")
    prev = client.post(
        "/api/datasets/preview",
        headers=headers,
        files={"file": ("test_crashes.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert prev.status_code == 200
    assert prev.json()["profile"]["row_count"] == 2
    assert prev.json()["profile"]["invalid_coordinates"] == 1

    ds = client.get("/api/data-sources").json()
    by_key = {x["source_key"]: x for x in ds}
    assert by_key["opencity_road_crashes"]["status"] == "BLOCKED"
    assert by_key["kaggle_traffic_pulse"]["status"] == "CONNECTED"
    assert by_key["tomtom_traffic"]["status"] in ("NOT_CONFIGURED", "CONNECTED")


def test_ml_prediction_and_reports_and_powerbi():
    models = client.get("/api/models").json()["models"]
    assert len(models) >= 10

    pred = client.post(
        "/api/predictions",
        json={
            "area_name": "Indiranagar",
            "road_name": "100 Feet Road",
            "target_date": "2026-12-26",
            "weather_conditions": "Clear",
            "roadwork_activity": False,
        },
    )
    assert pred.status_code == 200
    pbody = pred.json()
    assert pbody["predicted_traffic_volume"] > 0
    assert pbody["predicted_congestion_category"] in ("GREEN", "YELLOW", "ORANGE", "RED")

    for fmt in ("pdf", "xlsx", "csv"):
        rr = client.get(f"/api/reports/download?report_type=daily_traffic&fmt={fmt}")
        assert rr.status_code == 200
        assert len(rr.content) > 200

    pb = client.get("/api/reports/powerbi/vw_powerbi_congestion_summary?limit=10")
    assert pb.status_code == 200
    assert pb.json()["row_count"] > 0
