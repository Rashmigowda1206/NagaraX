from __future__ import annotations

import io
import json
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Optional

import httpx
import numpy as np
import pandas as pd
import pdfplumber
from lxml import etree
from shapely.geometry import Point
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import (
    AccidentRecord,
    Area,
    CongestionRecord,
    DataSourceConfiguration,
    Dataset,
    DatasetImportHistory,
    Road,
    TrafficIncident,
    TrafficObservation,
    TrafficSignal,
    TrafficViolation,
    TrafficVolume,
    WeatherObservation,
)
from app.ingestion.osm_service import is_within_bengaluru_bounds

settings = get_settings()

KAGGLE_DIRECT_URL = "https://www.kaggle.com/api/v1/datasets/download/preethamgouda/banglore-city-traffic-dataset"

WMO_LABELS = {
    0: "Clear",
    1: "Mainly Clear",
    2: "Partly Cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Fog",
    51: "Light Drizzle",
    53: "Drizzle",
    55: "Dense Drizzle",
    61: "Light Rain",
    63: "Rain",
    65: "Heavy Rain",
    80: "Rain Showers",
    81: "Rain Showers",
    82: "Heavy Showers",
    95: "Thunderstorm",
}


def classify_congestion(score: float, moderate: float = 35.0, heavy: float = 65.0, severe: float = 85.0) -> str:
    if score >= severe:
        return "RED"
    if score >= heavy:
        return "ORANGE"
    if score >= moderate:
        return "YELLOW"
    return "GREEN"


def _build_location_lookup(db: Session) -> dict[str, tuple[float, float, Optional[int]]]:
    lookup: dict[str, tuple[float, float, Optional[int]]] = {}
    for area in db.query(Area).all():
        lookup[area.name.lower()] = (area.lat, area.lon, area.id)
        lookup[area.canonical_name.lower()] = (area.lat, area.lon, area.id)
    return lookup


def _build_road_lookup(db: Session) -> dict[str, int]:
    lookup: dict[str, int] = {}
    for r in db.query(Road).all():
        key = r.name.lower()
        if key not in lookup:
            lookup[key] = r.id
    return lookup


def _match_location(
    area_name: str,
    road_name: str,
    loc_lookup: dict[str, tuple[float, float, Optional[int]]],
) -> tuple[float, float, Optional[int]]:
    for cand in (road_name.lower(), area_name.lower(), area_name.lower().replace(".", "")):
        if cand in loc_lookup:
            return loc_lookup[cand]
    # Substring fallback across verified Bengaluru locations
    for k, val in loc_lookup.items():
        if k in road_name.lower() or k in area_name.lower():
            return val
    return settings.default_lat, settings.default_lon, None


def import_kaggle_traffic_dataset(db: Session, imported_by: str = "system", force_download: bool = False) -> dict[str, Any]:
    """
    Download (if needed), inspect, profile, clean, and ingest Kaggle's
    'Bangalore City Traffic Dataset' (preethamgouda/banglore-city-traffic-dataset).
    Preserves RAW, CLEANED, and ANALYTICAL files separately.
    """
    raw_csv = settings.raw_dir / "Banglore_traffic_Dataset.csv"
    raw_zip = settings.raw_dir / "banglore-city-traffic-dataset.zip"

    if force_download or not raw_csv.exists():
        with httpx.Client(headers={"User-Agent": "NagaraX-TrafficIQ/1.0"}, follow_redirects=True, timeout=45.0) as client:
            resp = client.get(KAGGLE_DIRECT_URL)
            resp.raise_for_status()
            raw_zip.write_bytes(resp.content)
        with zipfile.ZipFile(io.BytesIO(raw_zip.read_bytes())) as zf:
            zf.extractall(settings.raw_dir)
        # Ensure expected CSV exists
        csv_candidates = list(settings.raw_dir.glob("*.csv"))
        if not raw_csv.exists() and csv_candidates:
            raw_csv = csv_candidates[0]

    if not raw_csv.exists():
        raise FileNotFoundError("Kaggle CSV not found after download attempt.")

    df_raw = pd.read_csv(raw_csv)
    records_read = int(len(df_raw))
    transformations: list[str] = [f"Loaded raw CSV {raw_csv.name} ({records_read} rows, {len(df_raw.columns)} cols)"]

    missing_total = int(df_raw.isna().sum().sum())
    dup_count = int(df_raw.duplicated().sum())
    df = df_raw.drop_duplicates().copy()
    if dup_count > 0:
        transformations.append(f"Removed {dup_count} exact duplicate rows")

    # Standardize timestamps and numeric columns
    df["Date_parsed"] = pd.to_datetime(df["Date"], errors="coerce")
    invalid_dates = int(df["Date_parsed"].isna().sum())
    df["Area Name"] = df["Area Name"].astype(str).str.strip().replace({"M.G. Road": "MG Road"})
    df["Road/Intersection Name"] = df["Road/Intersection Name"].astype(str).str.strip()

    numeric_cols = [
        "Traffic Volume",
        "Average Speed",
        "Travel Time Index",
        "Congestion Level",
        "Road Capacity Utilization",
        "Incident Reports",
        "Environmental Impact",
        "Public Transport Usage",
        "Traffic Signal Compliance",
        "Parking Usage",
        "Pedestrian and Cyclist Count",
    ]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Reject only rows violating domain invariants (never silently discard)
    valid_mask = (
        df["Date_parsed"].notna()
        & (df["Traffic Volume"] >= 0)
        & (df["Average Speed"] > 0)
        & (df["Average Speed"] <= 140)
        & (df["Congestion Level"] >= 0)
        & (df["Congestion Level"] <= 100)
    )
    df_rejected = df[~valid_mask].copy()
    df_clean = df[valid_mask].copy()
    records_rejected = int(len(df_rejected))
    if records_rejected > 0:
        rejected_path = settings.cleaned_dir / "kaggle_traffic_rejected.csv"
        df_rejected.to_csv(rejected_path, index=False)
        transformations.append(f"Quarantined {records_rejected} invalid rows to {rejected_path.name}")

    df_clean["observed_date"] = df_clean["Date_parsed"].dt.date
    df_clean["roadwork_bool"] = df_clean["Roadwork and Construction Activity"].astype(str).str.strip().str.lower().isin(["yes", "true", "1"])

    cleaned_path = settings.cleaned_dir / "kaggle_traffic_cleaned.csv"
    df_clean.drop(columns=["Date_parsed"]).to_csv(cleaned_path, index=False)
    transformations.append("Normalized area names ('M.G. Road' -> 'MG Road'), parsed ISO dates, validated speeds/volumes")

    # Analytical enrichments
    df_clean["congestion_category"] = df_clean["Congestion Level"].apply(classify_congestion)
    df_clean["traffic_density_score"] = (
        (df_clean["Traffic Volume"] / max(df_clean["Traffic Volume"].max(), 1)) * 60.0
        + (df_clean["Road Capacity Utilization"] * 0.4)
    ).round(2)
    analytical_path = settings.analytical_dir / "kaggle_traffic_analytical.csv"
    df_clean.drop(columns=["Date_parsed"]).to_csv(analytical_path, index=False)
    transformations.append("Computed congestion categories (GREEN/YELLOW/ORANGE/RED) and traffic density scores")

    quality_score = round(
        max(
            0.0,
            100.0
            - (missing_total / max(records_read * len(df_raw.columns), 1)) * 100.0
            - (dup_count / max(records_read, 1)) * 50.0
            - (records_rejected / max(records_read, 1)) * 100.0,
        ),
        2,
    )

    dataset = db.query(Dataset).filter(Dataset.slug == "bangalore-city-traffic-dataset").first()
    if not dataset:
        dataset = Dataset(
            name="Bangalore City Traffic Dataset",
            slug="bangalore-city-traffic-dataset",
            publisher="Preetham Gouda (Kaggle)",
            source_platform="Kaggle",
            source_url="https://www.kaggle.com/datasets/preethamgouda/banglore-city-traffic-dataset",
            file_format="CSV",
        )
        db.add(dataset)
        db.flush()

    date_min = str(df_clean["observed_date"].min())
    date_max = str(df_clean["observed_date"].max())
    dataset.record_count = int(len(df_clean))
    dataset.available_columns = list(df_raw.columns)
    dataset.data_period_start = date_min
    dataset.data_period_end = date_max
    dataset.import_status = "IMPORTED"
    dataset.data_quality_score = quality_score
    dataset.raw_file_path = str(raw_csv)
    dataset.cleaned_file_path = str(cleaned_path)
    dataset.analytical_file_path = str(analytical_path)

    # Clear previous Kaggle observations idempotently before bulk insert
    db.query(CongestionRecord).filter(CongestionRecord.source == "Kaggle: Banglore_traffic_Dataset").delete()
    db.query(TrafficVolume).filter(TrafficVolume.source == "Kaggle: Banglore_traffic_Dataset").delete()
    db.query(TrafficObservation).filter(TrafficObservation.dataset_id == dataset.id).delete()
    db.query(TrafficIncident).filter(TrafficIncident.source == "Kaggle: Banglore_traffic_Dataset").delete()
    db.flush()

    loc_lookup = _build_location_lookup(db)
    road_lookup = _build_road_lookup(db)

    obs_mappings: list[dict[str, Any]] = []
    vol_mappings: list[dict[str, Any]] = []
    cong_mappings: list[dict[str, Any]] = []
    inc_mappings: list[dict[str, Any]] = []

    for row in df_clean.itertuples(index=False):
        area_name = str(getattr(row, "_1", ""))  # fallback handled cleanly below via dict
    records = df_clean.to_dict(orient="records")
    for idx, rec in enumerate(records):
        area_name = rec["Area Name"]
        road_name = rec["Road/Intersection Name"]
        lat, lon, area_id = _match_location(area_name, road_name, loc_lookup)
        road_id = road_lookup.get(road_name.lower())
        obs_date = rec["observed_date"]
        obs_dt = datetime(obs_date.year, obs_date.month, obs_date.day, 9, 0, tzinfo=timezone.utc)
        pt_wkt = Point(lon, lat).wkt

        obs_mappings.append(
            {
                "dataset_id": dataset.id,
                "area_id": area_id,
                "road_id": road_id,
                "observed_date": obs_date,
                "observed_at": obs_dt,
                "area_name": area_name,
                "road_name": road_name,
                "traffic_volume": int(rec["Traffic Volume"]),
                "average_speed": float(rec["Average Speed"]),
                "travel_time_index": float(rec["Travel Time Index"]),
                "congestion_level": float(rec["Congestion Level"]),
                "road_capacity_utilization": float(rec["Road Capacity Utilization"]),
                "incident_reports": int(rec["Incident Reports"]),
                "environmental_impact": float(rec["Environmental Impact"]),
                "public_transport_usage": float(rec["Public Transport Usage"]),
                "traffic_signal_compliance": float(rec["Traffic Signal Compliance"]),
                "parking_usage": float(rec["Parking Usage"]),
                "pedestrian_cyclist_count": int(rec["Pedestrian and Cyclist Count"]),
                "weather_conditions": str(rec["Weather Conditions"]),
                "roadwork_activity": bool(rec["roadwork_bool"]),
                "congestion_category": rec["congestion_category"],
                "data_mode": "HISTORICAL",
                "source": "Kaggle: Banglore_traffic_Dataset",
                "lat": lat,
                "lon": lon,
                "geom": pt_wkt,
            }
        )
        vol_mappings.append(
            {
                "observed_date": obs_date,
                "area_name": area_name,
                "road_name": road_name,
                "vehicle_count": int(rec["Traffic Volume"]),
                "capacity_utilization": float(rec["Road Capacity Utilization"]),
                "density_score": float(rec["traffic_density_score"]),
                "data_mode": "HISTORICAL",
                "source": "Kaggle: Banglore_traffic_Dataset",
            }
        )
        cong_mappings.append(
            {
                "observed_date": obs_date,
                "area_name": area_name,
                "road_name": road_name,
                "congestion_score": float(rec["Congestion Level"]),
                "average_speed": float(rec["Average Speed"]),
                "travel_time_index": float(rec["Travel Time Index"]),
                "category": rec["congestion_category"],
                "data_mode": "HISTORICAL",
                "source": "Kaggle: Banglore_traffic_Dataset",
            }
        )

        # Create HISTORICAL alarm/incident entries strictly for significant incident reports (keep bounded & realistic)
        inc_count = int(rec["Incident Reports"])
        if inc_count >= 4 or (inc_count >= 2 and float(rec["Congestion Level"]) >= 96.0):
            sev = "CRITICAL" if inc_count >= 5 else "HIGH"
            inc_mappings.append(
                {
                    "event_type": "Historical accident concentration" if inc_count >= 3 else "Severe congestion",
                    "title": f"{inc_count} Incident Reports on {road_name}",
                    "location": f"{road_name}, {area_name}",
                    "area_name": area_name,
                    "severity": sev,
                    "source": "Kaggle: Banglore_traffic_Dataset",
                    "status": "HISTORICAL",
                    "data_mode": "HISTORICAL",
                    "is_historical": True,
                    "lat": lat,
                    "lon": lon,
                    "geom": pt_wkt,
                    "occurred_at": obs_dt,
                    "notes": f"Historical Kaggle record ({obs_date}): Congestion {rec['Congestion Level']:.1f}%, Avg Speed {rec['Average Speed']:.1f} km/h.",
                }
            )

    db.bulk_insert_mappings(TrafficObservation, obs_mappings)
    db.bulk_insert_mappings(TrafficVolume, vol_mappings)
    db.bulk_insert_mappings(CongestionRecord, cong_mappings)
    # Keep newest 120 significant historical incidents for crisp UI responsiveness while keeping full counts in observations
    if inc_mappings:
        inc_mappings.sort(key=lambda x: x["occurred_at"], reverse=True)
        db.bulk_insert_mappings(TrafficIncident, inc_mappings[:120])

    profile = {
        "rows_raw": records_read,
        "rows_cleaned": len(df_clean),
        "rows_rejected": records_rejected,
        "invalid_dates": invalid_dates,
        "areas": sorted(df_clean["Area Name"].unique().tolist()),
        "roads": sorted(df_clean["Road/Intersection Name"].unique().tolist()),
        "date_range": [date_min, date_max],
        "weather_distribution": df_clean["Weather Conditions"].value_counts().to_dict(),
    }

    db.add(
        DatasetImportHistory(
            dataset_id=dataset.id,
            status="SUCCESS",
            records_read=records_read,
            records_cleaned=len(df_clean),
            records_rejected=records_rejected,
            missing_values_count=missing_total,
            duplicate_rows_count=dup_count,
            invalid_coords_count=0,
            quality_score=quality_score,
            transformations_log=transformations,
            profile_summary=profile,
            imported_by=imported_by,
        )
    )

    src_cfg = db.query(DataSourceConfiguration).filter(DataSourceConfiguration.source_key == "kaggle_traffic_pulse").first()
    if src_cfg:
        src_cfg.status = "CONNECTED"
        src_cfg.status_reason = f"Imported {len(df_clean)} cleaned records ({date_min} to {date_max}). Quality: {quality_score}%."
        src_cfg.last_checked_at = datetime.now(timezone.utc)

    db.commit()
    return {
        "dataset_id": dataset.id,
        "dataset_name": dataset.name,
        "records_read": records_read,
        "records_cleaned": len(df_clean),
        "records_rejected": records_rejected,
        "quality_score": quality_score,
        "date_range": [date_min, date_max],
        "areas_count": len(profile["areas"]),
        "roads_count": len(profile["roads"]),
    }


def sync_open_meteo_weather(db: Session, fetch_historical_sample: bool = True) -> dict[str, Any]:
    """
    Fetch live weather conditions and recent daily archive for Bengaluru (12.9716, 77.5946)
    from Open-Meteo API.
    """
    lat, lon = settings.default_lat, settings.default_lon
    inserted = 0

    with httpx.Client(headers={"User-Agent": "NagaraX-TrafficIQ/1.0"}, timeout=20.0) as client:
        resp = client.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,precipitation,wind_speed_10m,weather_code",
                "hourly": "temperature_2m,precipitation,wind_speed_10m,weather_code",
                "past_days": 3,
                "forecast_days": 1,
                "timezone": "Asia/Kolkata",
            },
        )
        resp.raise_for_status()
        payload = resp.json()

        # Persist raw payload
        (settings.raw_dir / "open_meteo_bengaluru_latest.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

        current = payload.get("current", {})
        if current.get("time"):
            obs_dt = datetime.fromisoformat(current["time"]).replace(tzinfo=timezone.utc)
            wcode = int(current.get("weather_code", 0))
            exists = db.query(WeatherObservation).filter(
                WeatherObservation.observed_at == obs_dt,
                WeatherObservation.source == "Open-Meteo Live",
            ).first()
            if not exists:
                db.add(
                    WeatherObservation(
                        observed_at=obs_dt,
                        observed_date=obs_dt.date(),
                        lat=lat,
                        lon=lon,
                        temperature_c=current.get("temperature_2m"),
                        precipitation_mm=current.get("precipitation"),
                        wind_speed_kmh=current.get("wind_speed_10m"),
                        weather_code=wcode,
                        weather_label=WMO_LABELS.get(wcode, f"WMO {wcode}"),
                        is_forecast_or_current=True,
                        source="Open-Meteo Live",
                    )
                )
                inserted += 1

        # Also fetch historical daily weather overlapping the Kaggle 2024 window if requested
        if fetch_historical_sample:
            arch = client.get(
                "https://archive-api.open-meteo.com/v1/archive",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "start_date": "2024-01-01",
                    "end_date": "2024-08-09",
                    "daily": "temperature_2m_mean,precipitation_sum,wind_speed_10m_max,weather_code",
                    "timezone": "Asia/Kolkata",
                },
            )
            if arch.status_code == 200:
                arch_data = arch.json()
                (settings.raw_dir / "open_meteo_bengaluru_2024_archive.json").write_text(
                    json.dumps(arch_data, indent=2), encoding="utf-8"
                )
                daily = arch_data.get("daily", {})
                times = daily.get("time", [])
                temps = daily.get("temperature_2m_mean", [])
                precs = daily.get("precipitation_sum", [])
                winds = daily.get("wind_speed_10m_max", [])
                codes = daily.get("weather_code", [])
                for i, t_str in enumerate(times):
                    d_obj = date.fromisoformat(t_str)
                    obs_dt = datetime(d_obj.year, d_obj.month, d_obj.day, 12, 0, tzinfo=timezone.utc)
                    exists = db.query(WeatherObservation).filter(
                        WeatherObservation.observed_at == obs_dt,
                        WeatherObservation.source == "Open-Meteo Archive",
                    ).first()
                    if not exists:
                        wc = int(codes[i]) if i < len(codes) and codes[i] is not None else 0
                        db.add(
                            WeatherObservation(
                                observed_at=obs_dt,
                                observed_date=d_obj,
                                lat=lat,
                                lon=lon,
                                temperature_c=temps[i] if i < len(temps) else None,
                                precipitation_mm=precs[i] if i < len(precs) else None,
                                wind_speed_kmh=winds[i] if i < len(winds) else None,
                                weather_code=wc,
                                weather_label=WMO_LABELS.get(wc, f"WMO {wc}"),
                                is_forecast_or_current=False,
                                source="Open-Meteo Archive",
                            )
                        )
                        inserted += 1

    ds = db.query(Dataset).filter(Dataset.slug == "open-meteo-bengaluru").first()
    if ds:
        total_w = db.query(WeatherObservation).count()
        ds.record_count = total_w
        ds.import_status = "IMPORTED"
        ds.data_quality_score = 100.0
        ds.raw_file_path = str(settings.raw_dir / "open_meteo_bengaluru_latest.json")

    src = db.query(DataSourceConfiguration).filter(DataSourceConfiguration.source_key == "open_meteo").first()
    if src:
        src.status = "CONNECTED"
        src.status_reason = f"Live weather + 2024 historical archive synced ({inserted} new records)."
        src.last_checked_at = datetime.now(timezone.utc)

    db.commit()
    return {"inserted": inserted, "total_weather_records": db.query(WeatherObservation).count(), "current": payload.get("current", {})}


def parse_file_to_dataframe(file_path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Inspect CSV, Excel, GeoJSON, KML, or PDF and return DataFrame + extracted metadata."""
    ext = file_path.suffix.lower()
    meta: dict[str, Any] = {"format": ext.lstrip(".").upper(), "pdf_tables": 0}

    if ext == ".csv":
        df = pd.read_csv(file_path)
    elif ext in (".xlsx", ".xls"):
        df = pd.read_excel(file_path)
    elif ext in (".geojson", ".json"):
        raw = json.loads(file_path.read_text(encoding="utf-8"))
        features = raw.get("features", raw if isinstance(raw, list) else [])
        rows = []
        for feat in features:
            if isinstance(feat, dict) and "properties" in feat:
                row = dict(feat.get("properties") or {})
                geom = feat.get("geometry") or {}
                coords = geom.get("coordinates")
                if geom.get("type") == "Point" and isinstance(coords, list) and len(coords) >= 2:
                    row["longitude"] = coords[0]
                    row["latitude"] = coords[1]
                rows.append(row)
            elif isinstance(feat, dict):
                rows.append(feat)
        df = pd.DataFrame(rows)
    elif ext == ".kml":
        tree = etree.parse(str(file_path))
        ns = {"kml": "http://www.opengis.net/kml/2.2"}
        placemarks = tree.findall(".//kml:Placemark", ns) or tree.findall(".//Placemark")
        rows = []
        for pm in placemarks:
            name_el = pm.find("kml:name", ns) or pm.find("name")
            desc_el = pm.find("kml:description", ns) or pm.find("description")
            coord_el = pm.find(".//kml:coordinates", ns) or pm.find(".//coordinates")
            lon_v, lat_v = None, None
            if coord_el is not None and coord_el.text:
                parts = coord_el.text.strip().split()[0].split(",")
                if len(parts) >= 2:
                    lon_v, lat_v = float(parts[0]), float(parts[1])
            rows.append(
                {
                    "name": name_el.text.strip() if name_el is not None and name_el.text else "KML Feature",
                    "description": desc_el.text.strip() if desc_el is not None and desc_el.text else "",
                    "latitude": lat_v,
                    "longitude": lon_v,
                }
            )
        df = pd.DataFrame(rows)
    elif ext == ".pdf":
        all_rows: list[list[str]] = []
        headers: Optional[list[str]] = None
        table_count = 0
        with pdfplumber.open(str(file_path)) as pdf:
            for page in pdf.pages:
                for tbl in page.extract_tables() or []:
                    table_count += 1
                    cleaned_tbl = [[(c or "").strip() for c in r] for r in tbl if any(c for c in r)]
                    if not cleaned_tbl:
                        continue
                    if headers is None and len(cleaned_tbl) > 1:
                        headers = [h or f"col_{i}" for i, h in enumerate(cleaned_tbl[0])]
                        all_rows.extend(cleaned_tbl[1:])
                    else:
                        all_rows.extend(cleaned_tbl)
            if not all_rows:
                lines = []
                for p_idx, page in enumerate(pdf.pages, start=1):
                    txt = page.extract_text() or ""
                    for ln in txt.splitlines():
                        if ln.strip():
                            lines.append({"page": p_idx, "text": ln.strip()})
                df = pd.DataFrame(lines)
            else:
                width = len(headers) if headers else max(len(r) for r in all_rows)
                cols = headers or [f"col_{i}" for i in range(width)]
                norm_rows = [r[:width] + [""] * max(0, width - len(r)) for r in all_rows]
                df = pd.DataFrame(norm_rows, columns=cols)
        meta["pdf_tables"] = table_count
    else:
        raise ValueError(f"Unsupported dataset format: {ext}. Supported: CSV, XLSX, GeoJSON, KML, PDF.")

    return df, meta


def profile_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    missing_by_col = {str(k): int(v) for k, v in df.isna().sum().items()}
    dup_count = int(df.duplicated().sum()) if not df.empty else 0
    invalid_coords = 0
    lat_col = next((c for c in df.columns if str(c).lower() in ("lat", "latitude", "y")), None)
    lon_col = next((c for c in df.columns if str(c).lower() in ("lon", "lng", "longitude", "x")), None)
    if lat_col and lon_col:
        lats = pd.to_numeric(df[lat_col], errors="coerce")
        lons = pd.to_numeric(df[lon_col], errors="coerce")
        for la, lo in zip(lats, lons):
            if pd.notna(la) and pd.notna(lo) and not is_within_bengaluru_bounds(float(la), float(lo)):
                invalid_coords += 1

    return {
        "row_count": int(len(df)),
        "columns": [str(c) for c in df.columns],
        "dtypes": {str(c): str(t) for c, t in df.dtypes.items()},
        "missing_values": missing_by_col,
        "missing_total": sum(missing_by_col.values()),
        "duplicate_rows": dup_count,
        "invalid_coordinates": invalid_coords,
        "sample_rows": df.head(8).fillna("").to_dict(orient="records"),
    }


def ingest_uploaded_dataset(
    db: Session,
    file_path: Path,
    dataset_name: str,
    target_type: str,
    publisher: str,
    column_mapping: Optional[dict[str, str]] = None,
    imported_by: str = "admin",
) -> dict[str, Any]:
    """
    Ingest a user-uploaded CSV/Excel/GeoJSON/KML/PDF file into TrafficIQ
    with strict schema mapping, validation, and data quality scoring.
    target_type: 'accidents' | 'violations' | 'signals' | 'traffic' | 'safety_report'
    """
    df_raw, meta = parse_file_to_dataframe(file_path)
    profile = profile_dataframe(df_raw)
    mapping = column_mapping or {}
    df = df_raw.rename(columns={v: k for k, v in mapping.items() if v in df_raw.columns}).copy()

    slug = f"upload-{target_type}-{file_path.stem.lower().replace(' ', '-')[:40]}"
    ds = db.query(Dataset).filter(Dataset.slug == slug).first()
    if not ds:
        ds = Dataset(
            name=dataset_name,
            slug=slug,
            publisher=publisher or "Administrator Upload",
            source_platform="User Upload",
            file_format=meta["format"],
            license_info="User Provided",
        )
        db.add(ds)
        db.flush()

    loc_lookup = _build_location_lookup(db)
    records_read = int(len(df))
    records_cleaned = 0
    records_rejected = 0
    invalid_coords = 0
    transformations = [f"Parsed {file_path.name} ({meta['format']}), {records_read} rows"]

    if target_type == "accidents":
        for rec in df.to_dict(orient="records"):
            area_val = str(rec.get("area") or rec.get("area_name") or rec.get("location") or "Bengaluru").strip()
            loc_val = str(rec.get("location") or rec.get("road") or area_val).strip()
            sev = str(rec.get("severity") or "UNKNOWN").upper().strip()
            lat_raw = rec.get("latitude") or rec.get("lat")
            lon_raw = rec.get("longitude") or rec.get("lon") or rec.get("lng")
            lat_v, lon_v = None, None
            precision = "NO_COORDS"
            if pd.notna(lat_raw) and pd.notna(lon_raw):
                try:
                    la, lo = float(lat_raw), float(lon_raw)
                    if is_within_bengaluru_bounds(la, lo):
                        lat_v, lon_v = la, lo
                        precision = "EXACT_SOURCE"
                    else:
                        invalid_coords += 1
                except Exception:
                    invalid_coords += 1
            if lat_v is None and area_val.lower() in loc_lookup:
                lat_v, lon_v, _ = loc_lookup[area_val.lower()]
                precision = "AREA_CENTROID"

            dt_val = pd.to_datetime(rec.get("date") or rec.get("occurred_date") or rec.get("occurred_at"), errors="coerce")
            occ_date = dt_val.date() if pd.notna(dt_val) else None
            occ_dt = datetime(occ_date.year, occ_date.month, occ_date.day, tzinfo=timezone.utc) if occ_date else None

            db.add(
                AccidentRecord(
                    dataset_id=ds.id,
                    area_name=area_val,
                    location_text=loc_val,
                    occurred_at=occ_dt,
                    occurred_date=occ_date,
                    severity=sev,
                    fatalities=int(pd.to_numeric(rec.get("fatalities", 0), errors="coerce") or 0),
                    injuries=int(pd.to_numeric(rec.get("injuries", 0), errors="coerce") or 0),
                    cause=str(rec.get("cause") or "")[:190] or None,
                    lat=lat_v,
                    lon=lon_v,
                    coordinate_precision=precision,
                    geom=Point(lon_v, lat_v).wkt if lat_v is not None and lon_v is not None else None,
                    is_historical=True,
                    source=f"Uploaded: {dataset_name}",
                    raw_metadata={str(k): ("" if pd.isna(v) else str(v)) for k, v in rec.items()},
                )
            )
            records_cleaned += 1
        transformations.append("Ingested as HISTORICAL accident_records (coordinate precision explicitly tracked)")

    elif target_type == "violations":
        for rec in df.to_dict(orient="records"):
            area_val = str(rec.get("area") or rec.get("area_name") or rec.get("station") or "Bengaluru").strip()
            cat_val = str(rec.get("violation_category") or rec.get("category") or rec.get("offence") or "Traffic Violation").strip()
            cnt_val = int(pd.to_numeric(rec.get("count") or rec.get("violation_count") or 1, errors="coerce") or 1)
            fine_val = pd.to_numeric(rec.get("fine") or rec.get("fine_amount_inr"), errors="coerce")
            dt_val = pd.to_datetime(rec.get("date") or rec.get("recorded_date"), errors="coerce")
            rec_date = dt_val.date() if pd.notna(dt_val) else None
            lat_v, lon_v = None, None
            prec = "AREA_LEVEL"
            if area_val.lower() in loc_lookup:
                lat_v, lon_v, _ = loc_lookup[area_val.lower()]
            db.add(
                TrafficViolation(
                    dataset_id=ds.id,
                    area_name=area_val,
                    violation_category=cat_val,
                    violation_count=max(cnt_val, 0),
                    fine_amount_inr=float(fine_val) if pd.notna(fine_val) else None,
                    recorded_date=rec_date,
                    month_label=str(rec.get("month") or (rec_date.strftime("%Y-%m") if rec_date else "")),
                    geographic_precision=prec,
                    lat=lat_v,
                    lon=lon_v,
                    geom=Point(lon_v, lat_v).wkt if lat_v is not None and lon_v is not None else None,
                    source=f"Uploaded: {dataset_name}",
                )
            )
            records_cleaned += 1
        transformations.append("Ingested as area-level traffic_violations without fabricating street coordinates")

    elif target_type == "signals":
        for rec in df.to_dict(orient="records"):
            lat_raw = rec.get("latitude") or rec.get("lat")
            lon_raw = rec.get("longitude") or rec.get("lon") or rec.get("lng")
            if pd.isna(lat_raw) or pd.isna(lon_raw):
                records_rejected += 1
                continue
            try:
                la, lo = float(lat_raw), float(lon_raw)
            except Exception:
                records_rejected += 1
                continue
            if not is_within_bengaluru_bounds(la, lo):
                invalid_coords += 1
                records_rejected += 1
                continue
            name_val = str(rec.get("name") or rec.get("junction") or rec.get("intersection_name") or "Uploaded Signal").strip()
            db.add(
                TrafficSignal(
                    city_id=1,
                    intersection_name=name_val[:195],
                    lat=la,
                    lon=lo,
                    signal_type=str(rec.get("type") or "BTP Signal Data"),
                    attributes_json={str(k): ("" if pd.isna(v) else str(v)) for k, v in rec.items()},
                    geom=Point(lo, la).wkt,
                    source=f"Uploaded: {dataset_name}",
                )
            )
            records_cleaned += 1
        transformations.append("Validated Bengaluru bounds and imported static traffic signal coordinates")

    else:
        # Generic analytical/safety report tabular storage in cleaned/analytical CSV
        cleaned_out = settings.cleaned_dir / f"{slug}_cleaned.csv"
        df.to_csv(cleaned_out, index=False)
        ds.cleaned_file_path = str(cleaned_out)
        records_cleaned = records_read
        transformations.append(f"Stored extracted tabular report/dataset at {cleaned_out.name}")

    cleaned_out = settings.cleaned_dir / f"{slug}_cleaned.csv"
    df.to_csv(cleaned_out, index=False)

    q_score = round(
        max(0.0, 100.0 - (profile["missing_total"] / max(records_read * max(len(df.columns), 1), 1)) * 100.0 - (records_rejected / max(records_read, 1)) * 100.0),
        2,
    )
    ds.record_count = records_cleaned
    ds.available_columns = profile["columns"]
    ds.import_status = "IMPORTED"
    ds.data_quality_score = q_score
    ds.raw_file_path = str(file_path)
    ds.cleaned_file_path = str(cleaned_out)

    db.add(
        DatasetImportHistory(
            dataset_id=ds.id,
            status="SUCCESS",
            records_read=records_read,
            records_cleaned=records_cleaned,
            records_rejected=records_rejected,
            missing_values_count=profile["missing_total"],
            duplicate_rows_count=profile["duplicate_rows"],
            invalid_coords_count=invalid_coords,
            quality_score=q_score,
            transformations_log=transformations,
            profile_summary=profile,
            imported_by=imported_by,
        )
    )
    db.commit()
    return {
        "dataset_id": ds.id,
        "dataset_name": ds.name,
        "target_type": target_type,
        "records_read": records_read,
        "records_cleaned": records_cleaned,
        "records_rejected": records_rejected,
        "invalid_coordinates": invalid_coords,
        "quality_score": q_score,
    }
