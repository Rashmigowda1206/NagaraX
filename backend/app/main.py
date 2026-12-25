import asyncio
import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.analytics.traffic_analytics import generate_simulation_snapshot
from app.api.routers.analytics import (
    accidents_router,
    congestion_router,
    dashboard_router,
    hotspots_router,
    incidents_router,
    peak_hours_router,
    traffic_router,
    violations_router,
)
from app.api.routers.auth_users import auth_router, settings_router
from app.api.routers.geospatial import cities_router, map_router, road_network_router, roads_router
from app.api.routers.ml_datasets_reports import (
    data_sources_router,
    datasets_router,
    health_router,
    models_router,
    predictions_router,
    reports_router,
)
from app.core.config import get_settings
from app.db.init_db import init_database
from app.db.session import SessionLocal

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Smart City Traffic Intelligence & Command Operation Center for Bengaluru, Karnataka, India.",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    db = SessionLocal()
    try:
        init_database(db)
    finally:
        db.close()


for router in (
    auth_router,
    dashboard_router,
    cities_router,
    map_router,
    roads_router,
    traffic_router,
    congestion_router,
    accidents_router,
    hotspots_router,
    violations_router,
    peak_hours_router,
    road_network_router,
    predictions_router,
    models_router,
    incidents_router,
    datasets_router,
    data_sources_router,
    reports_router,
    settings_router,
    health_router,
):
    app.include_router(router)


@app.websocket("/ws/traffic")
async def websocket_traffic_stream(websocket: WebSocket, mode: str = "SIMULATION"):
    """
    WebSocket stream used strictly for explicitly labeled SIMULATION MODE updates
    or genuine configured LIVE DATA telemetry.
    """
    await websocket.accept()
    tick = 0
    try:
        while True:
            db = SessionLocal()
            try:
                if mode.upper() == "SIMULATION":
                    payload = generate_simulation_snapshot(db, tick=tick)
                else:
                    payload = {
                        "mode": mode.upper(),
                        "is_simulated": False,
                        "banner": "Live traffic stream requires a configured TomTom API key; use SIMULATION mode for synthetic wave testing.",
                    }
            finally:
                db.close()
            await websocket.send_text(json.dumps(payload))
            tick += 1
            await asyncio.sleep(5)
    except WebSocketDisconnect:
        return
