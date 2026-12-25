from datetime import datetime, timezone
from shapely.geometry import Polygon
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    ROLE_ADMINISTRATOR,
    ROLE_DATA_ANALYST,
    ROLE_OPERATIONS_STAFF,
    ROLE_TRAFFIC_MANAGER,
    hash_password,
)
from app.db.models import (
    ApplicationSetting,
    City,
    DataSourceConfiguration,
    Dataset,
    Role,
    User,
)
from app.db.powerbi_views import ensure_analytical_views
from app.db.session import Base, engine

settings = get_settings()

DEFAULT_DATA_SOURCES = [
    {
        "source_key": "kaggle_traffic_pulse",
        "display_name": "Bangalore City Traffic Dataset (Kaggle)",
        "platform": "Kaggle",
        "source_type": "CSV Dataset (Primary Traffic Analytics)",
        "endpoint_or_url": "https://www.kaggle.com/datasets/preethamgouda/banglore-city-traffic-dataset",
        "status": "CONNECTED",
        "status_reason": "Public Kaggle dataset endpoint accessible (8,936 historical rows, 2022-01-01 to 2024-08-09).",
        "license_info": "Kaggle Dataset Page (check upstream license before commercial use)",
        "supports_live": False,
    },
    {
        "source_key": "opencity_road_crashes",
        "display_name": "Bengaluru Road Crashes (OpenCity / BTP)",
        "platform": "OpenCity (data.opencity.in)",
        "source_type": "CSV / GeoJSON / Manual Upload",
        "endpoint_or_url": "https://data.opencity.in/dataset/",
        "status": "BLOCKED",
        "status_reason": "Automated HTTP fetch returned HTTP 403 Cloudflare anti-bot challenge (Cf-Mitigated: challenge). Use manual browser download + Dataset Management UI upload.",
        "license_info": "OpenCity / CC-BY / Govt Open Data",
        "supports_live": False,
    },
    {
        "source_key": "opencity_traffic_violations",
        "display_name": "Bengaluru Traffic Violations (OpenCity / BTP)",
        "platform": "OpenCity (data.opencity.in)",
        "source_type": "CSV / Excel / Manual Upload",
        "endpoint_or_url": "https://data.opencity.in/dataset/?organization=bengaluru-traffic-police",
        "status": "BLOCKED",
        "status_reason": "Automated HTTP fetch returned HTTP 403 Cloudflare anti-bot challenge. Use manual download + UI upload.",
        "license_info": "OpenCity / Bengaluru Traffic Police",
        "supports_live": False,
    },
    {
        "source_key": "opencity_traffic_signals",
        "display_name": "Bengaluru Traffic Signal Data (OpenCity)",
        "platform": "OpenCity (data.opencity.in)",
        "source_type": "CSV / KML / GeoJSON",
        "endpoint_or_url": "https://data.opencity.in/dataset/bengaluru-city-traffic-signal-data",
        "status": "BLOCKED",
        "status_reason": "Automated HTTP fetch returned HTTP 403 Cloudflare challenge. OSM highway=traffic_signals provides verified Bengaluru signal locations; upload OpenCity KML/CSV manually for BTP attributes.",
        "license_info": "OpenCity / Bengaluru Traffic Police",
        "supports_live": False,
    },
    {
        "source_key": "opencity_road_safety_2024",
        "display_name": "Bengaluru Road Safety Report 2024 (OpenCity)",
        "platform": "OpenCity (data.opencity.in)",
        "source_type": "PDF Statistical Report",
        "endpoint_or_url": "https://data.opencity.in/",
        "status": "BLOCKED",
        "status_reason": "Automated HTTP fetch returned HTTP 403 Cloudflare challenge. Upload downloaded PDF via Dataset Management for table extraction.",
        "license_info": "OpenCity / BTP Annual Report",
        "supports_live": False,
    },
    {
        "source_key": "openstreetmap",
        "display_name": "OpenStreetMap Road Network & Traffic Signals",
        "platform": "OpenStreetMap (Overpass & Nominatim)",
        "source_type": "Geospatial Vector Geometry (GeoJSON)",
        "endpoint_or_url": "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
        "status": "CONNECTED",
        "status_reason": "Verified OSM Bengaluru road geometries, landmarks, and static signal locations (does NOT provide live traffic conditions).",
        "license_info": "ODbL 1.0 (OpenStreetMap contributors)",
        "supports_live": False,
    },
    {
        "source_key": "geofabrik_india",
        "display_name": "Geofabrik India / South Zone OSM Extract",
        "platform": "Geofabrik",
        "source_type": "Offline OSM PBF Extract",
        "endpoint_or_url": "https://download.geofabrik.de/asia/india.html",
        "status": "AVAILABLE",
        "status_reason": "Download page verified HTTP 200. Available for offline regional GIS ingestion.",
        "license_info": "ODbL 1.0 (OpenStreetMap contributors)",
        "supports_live": False,
    },
    {
        "source_key": "open_meteo",
        "display_name": "Open-Meteo Weather & Historical Weather API",
        "platform": "Open-Meteo",
        "source_type": "Live & Historical Weather JSON API",
        "endpoint_or_url": "https://api.open-meteo.com/v1/forecast",
        "status": "CONNECTED",
        "status_reason": "Live weather feed for Bengaluru (12.9716, 77.5946) verified HTTP 200.",
        "license_info": "CC BY 4.0 (Non-commercial free tier)",
        "supports_live": True,
    },
    {
        "source_key": "tomtom_traffic",
        "display_name": "TomTom Traffic Flow & Travel-Time API",
        "platform": "TomTom Developer",
        "source_type": "Live Traffic Benchmark API",
        "endpoint_or_url": "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json",
        "status": "NOT_CONFIGURED",
        "status_reason": "No TOMTOM_API_KEY configured. Configure a valid developer API key in System Settings to enable live TomTom flow comparison.",
        "license_info": "TomTom Developer Terms (API Key Required)",
        "supports_live": True,
    },
    {
        "source_key": "user_uploads",
        "display_name": "Administrator Custom Dataset Uploads",
        "platform": "TrafficIQ Ingestion Engine",
        "source_type": "CSV / Excel / GeoJSON / KML / PDF / GTFS",
        "endpoint_or_url": "/api/datasets/upload",
        "status": "READY",
        "status_reason": "Accepts manual uploads with column preview, schema mapping, and quality profiling.",
        "license_info": "User / Organization Provided",
        "supports_live": False,
    },
]

DEFAULT_DATASET_REGISTRY = [
    {
        "name": "Bangalore City Traffic Dataset",
        "slug": "bangalore-city-traffic-dataset",
        "publisher": "Preetham Gouda (Kaggle)",
        "source_platform": "Kaggle",
        "source_url": "https://www.kaggle.com/datasets/preethamgouda/banglore-city-traffic-dataset",
        "file_format": "CSV",
        "license_info": "Kaggle Public Dataset",
        "notes": "Primary historical Bengaluru road-level traffic volume, speed, congestion, TTI, capacity, weather, and roadwork dataset.",
    },
    {
        "name": "OpenStreetMap Bengaluru Road Network",
        "slug": "osm-bengaluru-roads",
        "publisher": "OpenStreetMap Contributors",
        "source_platform": "OpenStreetMap",
        "source_url": "https://www.openstreetmap.org/",
        "file_format": "GeoJSON",
        "license_info": "ODbL 1.0",
        "notes": "Real Bengaluru motorway, trunk, primary, and secondary road geometries, intersections, and static signal locations.",
    },
    {
        "name": "Open-Meteo Bengaluru Weather Observations",
        "slug": "open-meteo-bengaluru",
        "publisher": "Open-Meteo",
        "source_platform": "Open-Meteo API",
        "source_url": "https://open-meteo.com/",
        "file_format": "JSON API",
        "license_info": "CC BY 4.0",
        "notes": "Real-time & historical meteorological observations for (12.9716, 77.5946).",
    },
    {
        "name": "Bengaluru Road Crashes (OpenCity)",
        "slug": "opencity-bengaluru-crashes",
        "publisher": "Bengaluru Traffic Police / OpenCity",
        "source_platform": "OpenCity",
        "source_url": "https://data.opencity.in/dataset/",
        "file_format": "CSV",
        "license_info": "OpenCity / Government Open Data",
        "import_status": "BLOCKED_CLOUDFLARE",
        "notes": "Automated fetch blocked by Cloudflare challenge; upload downloaded CSV via Dataset Management.",
    },
    {
        "name": "Bengaluru Traffic Violations (OpenCity)",
        "slug": "opencity-bengaluru-violations",
        "publisher": "Bengaluru Traffic Police / OpenCity",
        "source_platform": "OpenCity",
        "source_url": "https://data.opencity.in/dataset/?organization=bengaluru-traffic-police",
        "file_format": "CSV",
        "license_info": "OpenCity / Government Open Data",
        "import_status": "BLOCKED_CLOUDFLARE",
        "notes": "Automated fetch blocked by Cloudflare challenge; upload downloaded CSV/Excel via Dataset Management.",
    },
    {
        "name": "Bengaluru Road Safety Report 2024 (OpenCity)",
        "slug": "opencity-road-safety-2024",
        "publisher": "Bengaluru Traffic Police / OpenCity",
        "source_platform": "OpenCity",
        "source_url": "https://data.opencity.in/",
        "file_format": "PDF",
        "license_info": "OpenCity / BTP",
        "import_status": "BLOCKED_CLOUDFLARE",
        "notes": "Automated fetch blocked by Cloudflare challenge; upload PDF for table extraction.",
    },
]


def init_database(db: Session) -> City:
    Base.metadata.create_all(bind=engine)
    ensure_analytical_views(engine)

    # 1. Roles
    role_specs = [
        (ROLE_ADMINISTRATOR, "Full system, user, dataset, model, and settings administration", {"all": True}),
        (ROLE_TRAFFIC_MANAGER, "Operational oversight, alerts, reports, and traffic insights", {"manage_incidents": True, "reports": True, "retrain": True}),
        (ROLE_DATA_ANALYST, "Dataset inspection, analytics, ML training, and Power BI exports", {"datasets": True, "ml": True, "reports": True}),
        (ROLE_OPERATIONS_STAFF, "Command center monitoring, alert acknowledgment, and incident triage", {"acknowledge_alerts": True, "view": True}),
    ]
    roles_by_name: dict[str, Role] = {}
    for rname, rdesc, rperm in role_specs:
        role = db.query(Role).filter(Role.name == rname).first()
        if not role:
            role = Role(name=rname, description=rdesc, permissions=rperm)
            db.add(role)
            db.flush()
        roles_by_name[rname] = role

    # 2. Seed operational accounts (for evaluation & role-based testing)
    default_users = [
        ("admin", "admin@trafficiq-bengaluru.in", "Command Center Administrator", "Admin@TrafficIQ2026", ROLE_ADMINISTRATOR),
        ("manager", "manager@trafficiq-bengaluru.in", "Bengaluru Traffic Manager", "Manager@TrafficIQ2026", ROLE_TRAFFIC_MANAGER),
        ("analyst", "analyst@trafficiq-bengaluru.in", "Urban Mobility Data Analyst", "Analyst@TrafficIQ2026", ROLE_DATA_ANALYST),
        ("operator", "operator@trafficiq-bengaluru.in", "Control Room Operations Staff", "Operator@TrafficIQ2026", ROLE_OPERATIONS_STAFF),
    ]
    for uname, email, full_name, pwd, rname in default_users:
        if not db.query(User).filter(User.username == uname).first():
            db.add(
                User(
                    username=uname,
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(pwd),
                    role_id=roles_by_name[rname].id,
                    is_active=True,
                )
            )

    # 3. City (strictly Bengaluru, Karnataka, India)
    city = db.query(City).filter(City.name == "Bengaluru").first()
    bbox_poly = Polygon([
        (settings.bbox_west, settings.bbox_south),
        (settings.bbox_east, settings.bbox_south),
        (settings.bbox_east, settings.bbox_north),
        (settings.bbox_west, settings.bbox_north),
        (settings.bbox_west, settings.bbox_south),
    ]).wkt
    if not city:
        city = City(
            name="Bengaluru",
            state="Karnataka",
            country="India",
            center_lat=settings.default_lat,
            center_lon=settings.default_lon,
            default_zoom=settings.default_zoom,
            bbox_south=settings.bbox_south,
            bbox_west=settings.bbox_west,
            bbox_north=settings.bbox_north,
            bbox_east=settings.bbox_east,
            boundary_geom=bbox_poly,
            is_locked_default=True,
        )
        db.add(city)
        db.flush()

    # 4. Data Source Configurations
    for src in DEFAULT_DATA_SOURCES:
        existing = db.query(DataSourceConfiguration).filter(DataSourceConfiguration.source_key == src["source_key"]).first()
        if not existing:
            row_data = dict(src)
            if row_data["source_key"] == "tomtom_traffic" and settings.tomtom_api_key:
                row_data["status"] = "CONNECTED"
                row_data["status_reason"] = "TomTom developer API key configured via environment."
            row_data["last_checked_at"] = datetime.now(timezone.utc)
            db.add(DataSourceConfiguration(**row_data))

    # 5. Dataset Registry entries
    for ds in DEFAULT_DATASET_REGISTRY:
        if not db.query(Dataset).filter(Dataset.slug == ds["slug"]).first():
            db.add(Dataset(**ds))

    # 6. Application Settings
    default_settings = [
        ("city_config", {"city": "Bengaluru", "state": "Karnataka", "country": "India", "locked": True, "lat": 12.9716, "lon": 77.5946, "zoom": 11.2}, "geography"),
        ("map_bounds", {"south": settings.bbox_south, "west": settings.bbox_west, "north": settings.bbox_north, "east": settings.bbox_east}, "geography"),
        ("congestion_thresholds", {"moderate_min": 35, "heavy_min": 65, "severe_min": 85}, "analytics"),
        ("alert_thresholds", {"severe_congestion_score": 85, "speed_drop_kph": 20, "incident_alert_min": 2}, "alerts"),
        ("operating_mode", {"default_mode": "HISTORICAL", "simulation_tick_seconds": 6}, "system"),
        ("tomtom_config", {"configured": bool(settings.tomtom_api_key), "api_key_masked": "****" if settings.tomtom_api_key else ""}, "integrations"),
        ("theme", {"mode": "smart_city_dark_blue", "primary_bg": "#080D1C", "panel_bg": "#111A35", "road_blue": "#347FFF"}, "ui"),
    ]
    for key, val, cat in default_settings:
        if not db.query(ApplicationSetting).filter(ApplicationSetting.setting_key == key).first():
            db.add(ApplicationSetting(setting_key=key, setting_value=val, category=cat))

    db.commit()
    return city
