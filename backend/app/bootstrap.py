from app.db.session import SessionLocal
from app.db.init_db import init_database
from app.ingestion.osm_service import (
    sync_verified_bengaluru_locations,
    sync_osm_road_network_and_signals,
)
from app.ingestion.data_pipeline import (
    import_kaggle_traffic_dataset,
    sync_open_meteo_weather,
)
from app.analytics.traffic_analytics import detect_accident_hotspots


def bootstrap_all(force_refresh: bool = False) -> dict:
    db = SessionLocal()
    try:
        print("[1/5] Initializing database & views...", flush=True)
        city = init_database(db)
        print("[2/5] Resolving verified Bengaluru OSM locations...", flush=True)
        loc_res = sync_verified_bengaluru_locations(db, city, force_refresh=force_refresh)
        print(f"      -> {loc_res['resolved']} locations resolved", flush=True)
        print("[3/5] Fetching Bengaluru OSM road network & traffic signals...", flush=True)
        osm_res = sync_osm_road_network_and_signals(db, city, force_refresh=force_refresh)
        print(f"      -> {osm_res['roads_imported']} roads, {osm_res['signals_imported']} signals", flush=True)
        print("[4/5] Importing Kaggle Bangalore City Traffic Dataset...", flush=True)
        kag_res = import_kaggle_traffic_dataset(db, imported_by="bootstrap", force_download=force_refresh)
        print(f"      -> {kag_res['records_cleaned']} traffic observations imported", flush=True)
        print("[5/5] Syncing Open-Meteo Bengaluru weather & running hotspot detection...", flush=True)
        try:
            weather_res = sync_open_meteo_weather(db, fetch_historical_sample=True)
        except Exception as exc:
            weather_res = {"error": str(exc)}
        hs_res = detect_accident_hotspots(db)
        return {
            "city": city.name,
            "locations": loc_res,
            "osm": osm_res,
            "kaggle": kag_res,
            "weather": weather_res,
            "hotspots": {"count": hs_res["hotspot_count"], "source_type": hs_res["source_type"]},
        }
    finally:
        db.close()


if __name__ == "__main__":
    import json
    result = bootstrap_all(force_refresh=False)
    print(json.dumps(result, indent=2, default=str), flush=True)
