import json
import os
from pathlib import Path
from typing import Any, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    ROLE_ADMINISTRATOR,
    ROLE_DATA_ANALYST,
    ROLE_TRAFFIC_MANAGER,
    record_audit_log,
    require_roles,
)
from app.db.models import (
    City,
    DataSourceConfiguration,
    Dataset,
    DatasetImportHistory,
    ModelMetric,
    ModelRegistry,
    PredictionResult,
)
from app.db.powerbi_views import POWERBI_VIEWS_SQL
from app.db.session import engine, get_database_backend_info, get_db
from app.ingestion.data_pipeline import (
    import_kaggle_traffic_dataset,
    ingest_uploaded_dataset,
    parse_file_to_dataframe,
    profile_dataframe,
    sync_open_meteo_weather,
)
from app.ingestion.osm_service import sync_osm_road_network_and_signals, sync_verified_bengaluru_locations
from app.ml.ml_pipeline import predict_traffic_scenario, train_all_models
from app.reports.report_service import REPORT_TYPES, generate_report_bytes

models_router = APIRouter(prefix="/api/models", tags=["Machine Learning Registry"])
predictions_router = APIRouter(prefix="/api/predictions", tags=["Traffic Predictions"])
datasets_router = APIRouter(prefix="/api/datasets", tags=["Dataset Management"])
data_sources_router = APIRouter(prefix="/api/data-sources", tags=["Data Source Management"])
reports_router = APIRouter(prefix="/api/reports", tags=["Reports & Power BI"])
health_router = APIRouter(prefix="/api/health", tags=["System Health"])

settings = get_settings()


class PredictionRequest(BaseModel):
    area_name: str
    road_name: str
    target_date: str
    weather_conditions: str = "Clear"
    roadwork_activity: bool = False


@models_router.get("")
def list_models(db: Session = Depends(get_db)):
    models = db.query(ModelRegistry).order_by(ModelRegistry.trained_at.desc()).all()
    out = []
    for m in models:
        metrics = db.query(ModelMetric).filter(ModelMetric.model_id == m.id).all()
        out.append(
            {
                "id": m.id,
                "model_key": m.model_key,
                "task_name": m.task_name,
                "algorithm": m.algorithm,
                "version": m.version,
                "artifact_path": m.artifact_path,
                "feature_columns": m.feature_columns,
                "target_column": m.target_column,
                "train_rows": m.train_rows,
                "test_rows": m.test_rows,
                "split_strategy": m.split_strategy,
                "is_active": m.is_active,
                "notes": m.notes,
                "trained_at": m.trained_at.isoformat() if m.trained_at else None,
                "metrics": [
                    {"name": met.metric_name, "value": met.metric_value, "details": met.details_json}
                    for met in metrics
                ],
            }
        )
    return {"models": out}


@models_router.post("/train")
def trigger_training(
    request: Request,
    user=Depends(require_roles(ROLE_ADMINISTRATOR, ROLE_DATA_ANALYST, ROLE_TRAFFIC_MANAGER)),
    db: Session = Depends(get_db),
):
    res = train_all_models(db)
    record_audit_log(db, user.username, "TRAIN_ML_MODELS", "model_registry", res, request)
    return {"status": "trained", "summary": res}


@predictions_router.post("")
def run_prediction(payload: PredictionRequest, db: Session = Depends(get_db)):
    try:
        return predict_traffic_scenario(
            db,
            area_name=payload.area_name,
            road_name=payload.road_name,
            target_date_str=payload.target_date,
            weather_conditions=payload.weather_conditions,
            roadwork_activity=payload.roadwork_activity,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@predictions_router.get("/history")
def prediction_history(limit: int = 30, db: Session = Depends(get_db)):
    rows = db.query(PredictionResult).order_by(PredictionResult.created_at.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "task_name": r.task_name,
            "area_name": r.area_name,
            "road_name": r.road_name,
            "target_date": r.target_date,
            "predicted_value": r.predicted_value,
            "confidence_score": r.confidence_score,
            "details": r.details_json,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@datasets_router.get("")
def list_datasets(db: Session = Depends(get_db)):
    datasets = db.query(Dataset).order_by(Dataset.id).all()
    history = db.query(DatasetImportHistory).order_by(DatasetImportHistory.created_at.desc()).limit(30).all()
    return {
        "datasets": [
            {
                "id": d.id,
                "name": d.name,
                "slug": d.slug,
                "publisher": d.publisher,
                "source_platform": d.source_platform,
                "source_url": d.source_url,
                "geographic_scope": d.geographic_scope,
                "file_format": d.file_format,
                "record_count": d.record_count,
                "available_columns": d.available_columns,
                "data_period": f"{d.data_period_start} to {d.data_period_end}" if d.data_period_start else "N/A",
                "license_info": d.license_info,
                "import_status": d.import_status,
                "data_quality_score": d.data_quality_score,
                "raw_file_path": d.raw_file_path,
                "cleaned_file_path": d.cleaned_file_path,
                "analytical_file_path": d.analytical_file_path,
                "notes": d.notes,
                "last_updated": d.last_updated.isoformat() if d.last_updated else None,
            }
            for d in datasets
        ],
        "import_history": [
            {
                "id": h.id,
                "dataset_id": h.dataset_id,
                "status": h.status,
                "records_read": h.records_read,
                "records_cleaned": h.records_cleaned,
                "records_rejected": h.records_rejected,
                "missing_values_count": h.missing_values_count,
                "duplicate_rows_count": h.duplicate_rows_count,
                "invalid_coords_count": h.invalid_coords_count,
                "quality_score": h.quality_score,
                "transformations_log": h.transformations_log,
                "imported_by": h.imported_by,
                "created_at": h.created_at.isoformat() if h.created_at else None,
            }
            for h in history
        ],
    }


@datasets_router.post("/sync/kaggle")
def sync_kaggle(
    request: Request,
    force_download: bool = False,
    user=Depends(require_roles(ROLE_ADMINISTRATOR, ROLE_DATA_ANALYST)),
    db: Session = Depends(get_db),
):
    res = import_kaggle_traffic_dataset(db, imported_by=user.username, force_download=force_download)
    record_audit_log(db, user.username, "SYNC_KAGGLE_DATASET", "datasets", res, request)
    return res


@datasets_router.post("/sync/osm")
def sync_osm(
    request: Request,
    force_refresh: bool = False,
    user=Depends(require_roles(ROLE_ADMINISTRATOR, ROLE_DATA_ANALYST)),
    db: Session = Depends(get_db),
):
    city = db.query(City).filter(City.name == "Bengaluru").first()
    loc_res = sync_verified_bengaluru_locations(db, city, force_refresh=force_refresh)
    osm_res = sync_osm_road_network_and_signals(db, city, force_refresh=force_refresh)
    record_audit_log(db, user.username, "SYNC_OSM_NETWORK", "osm", osm_res, request)
    return {"locations": loc_res, "osm": osm_res}


@datasets_router.post("/sync/weather")
def sync_weather(
    request: Request,
    user=Depends(require_roles(ROLE_ADMINISTRATOR, ROLE_DATA_ANALYST, ROLE_TRAFFIC_MANAGER)),
    db: Session = Depends(get_db),
):
    res = sync_open_meteo_weather(db, fetch_historical_sample=True)
    record_audit_log(db, user.username, "SYNC_OPEN_METEO", "weather", res, request)
    return res


@datasets_router.post("/preview")
async def preview_uploaded_file(
    file: UploadFile = File(...),
    _=Depends(require_roles(ROLE_ADMINISTRATOR, ROLE_DATA_ANALYST)),
):
    dest = settings.uploads_dir / file.filename
    dest.write_bytes(await file.read())
    df, meta = parse_file_to_dataframe(dest)
    prof = profile_dataframe(df)
    return {"filename": file.filename, "saved_path": str(dest), "meta": meta, "profile": prof}


@datasets_router.post("/upload")
async def upload_and_import_dataset(
    request: Request,
    file: UploadFile = File(...),
    dataset_name: str = Form(...),
    target_type: str = Form("accidents"),
    publisher: str = Form("OpenCity / Manual Upload"),
    column_mapping_json: str = Form("{}"),
    user=Depends(require_roles(ROLE_ADMINISTRATOR, ROLE_DATA_ANALYST)),
    db: Session = Depends(get_db),
):
    dest = settings.uploads_dir / file.filename
    dest.write_bytes(await file.read())
    try:
        col_map = json.loads(column_mapping_json) if column_mapping_json else {}
    except Exception:
        col_map = {}
    res = ingest_uploaded_dataset(
        db,
        file_path=dest,
        dataset_name=dataset_name,
        target_type=target_type,
        publisher=publisher,
        column_mapping=col_map,
        imported_by=user.username,
    )
    record_audit_log(db, user.username, "UPLOAD_IMPORT_DATASET", dataset_name, res, request)
    return res


@data_sources_router.get("")
def list_data_sources(db: Session = Depends(get_db)):
    items = db.query(DataSourceConfiguration).order_by(DataSourceConfiguration.id).all()
    return [
        {
            "id": s.id,
            "source_key": s.source_key,
            "display_name": s.display_name,
            "platform": s.platform,
            "source_type": s.source_type,
            "endpoint_or_url": s.endpoint_or_url,
            "status": s.status,
            "status_reason": s.status_reason,
            "license_info": s.license_info,
            "supports_live": s.supports_live,
            "last_checked_at": s.last_checked_at.isoformat() if s.last_checked_at else None,
        }
        for s in items
    ]


@reports_router.get("/types")
def list_report_types():
    return {
        "report_types": REPORT_TYPES,
        "formats": ["pdf", "xlsx", "csv"],
        "powerbi_views": list(POWERBI_VIEWS_SQL.keys()),
    }


@reports_router.get("/download")
def download_report(
    report_type: str = "daily_traffic",
    fmt: str = "pdf",
    area: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: Session = Depends(get_db),
):
    content, media_type, filename = generate_report_bytes(
        db, report_type=report_type, fmt=fmt, area=area, date_from=date_from, date_to=date_to
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@reports_router.get("/powerbi/{view_name}")
def get_powerbi_view_data(view_name: str, limit: int = 500, fmt: str = "json", db: Session = Depends(get_db)):
    if view_name not in POWERBI_VIEWS_SQL:
        raise HTTPException(status_code=404, detail=f"Unknown Power BI view '{view_name}'")
    rows = db.execute(text(f"SELECT * FROM {view_name} LIMIT :lim"), {"lim": min(limit, 5000)}).mappings().all()
    records = [dict(r) for r in rows]
    if fmt.lower() == "csv":
        import pandas as pd
        csv_bytes = pd.DataFrame(records).to_csv(index=False).encode("utf-8")
        return Response(
            content=csv_bytes,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{view_name}.csv"'},
        )
    return {"view_name": view_name, "row_count": len(records), "rows": records}


@health_router.get("")
def system_health(db: Session = Depends(get_db)):
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "HEALTHY" if db_ok else "DEGRADED",
        "application": settings.app_name,
        "city": "Bengaluru, Karnataka, India",
        "timezone": settings.timezone,
        "realtime_transport": "polling" if os.environ.get("VERCEL") else "websocket",
        "database": get_database_backend_info(),
        "counts": {
            "datasets": db.query(Dataset).count(),
            "datasets_imported": db.query(Dataset).filter(Dataset.import_status == "IMPORTED").count(),
            "models_registered": db.query(ModelRegistry).count(),
        },
    }
