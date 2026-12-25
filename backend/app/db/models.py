from datetime import datetime, date
from typing import Optional
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.db.types import SpatialGeometry


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    permissions: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    users: Mapped[list["User"]] = relationship(back_populates="role")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    role: Mapped["Role"] = relationship(back_populates="users")


class City(Base):
    __tablename__ = "cities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    country: Mapped[str] = mapped_column(String(100), nullable=False)
    center_lat: Mapped[float] = mapped_column(Float, nullable=False)
    center_lon: Mapped[float] = mapped_column(Float, nullable=False)
    default_zoom: Mapped[float] = mapped_column(Float, default=11.2)
    bbox_south: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_west: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_north: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_east: Mapped[float] = mapped_column(Float, nullable=False)
    boundary_geom: Mapped[Optional[str]] = mapped_column(SpatialGeometry("POLYGON", 4326))
    is_locked_default: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    areas: Mapped[list["Area"]] = relationship(back_populates="city")


class Area(Base):
    __tablename__ = "areas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    city_id: Mapped[int] = mapped_column(ForeignKey("cities.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    canonical_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    zone_type: Mapped[str] = mapped_column(String(60), default="locality")
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    osm_place_id: Mapped[Optional[str]] = mapped_column(String(80))
    display_name: Mapped[Optional[str]] = mapped_column(Text)
    geom: Mapped[Optional[str]] = mapped_column(SpatialGeometry("POINT", 4326))
    is_required_landmark: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    city: Mapped["City"] = relationship(back_populates="areas")


class Road(Base):
    __tablename__ = "roads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    city_id: Mapped[int] = mapped_column(ForeignKey("cities.id"), nullable=False, index=True)
    area_id: Mapped[Optional[int]] = mapped_column(ForeignKey("areas.id"), index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    osm_way_id: Mapped[Optional[int]] = mapped_column(Integer, index=True)
    highway_class: Mapped[str] = mapped_column(String(60), default="primary")
    length_km: Mapped[float] = mapped_column(Float, default=0.0)
    lanes: Mapped[Optional[int]] = mapped_column(Integer)
    maxspeed_kph: Mapped[Optional[float]] = mapped_column(Float)
    oneway: Mapped[bool] = mapped_column(Boolean, default=False)
    center_lat: Mapped[float] = mapped_column(Float, nullable=False)
    center_lon: Mapped[float] = mapped_column(Float, nullable=False)
    geojson_coords: Mapped[Optional[list]] = mapped_column(JSON)
    geom: Mapped[Optional[str]] = mapped_column(SpatialGeometry("LINESTRING", 4326))
    degree_centrality: Mapped[Optional[float]] = mapped_column(Float)
    betweenness_centrality: Mapped[Optional[float]] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(80), default="OpenStreetMap")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    segments: Mapped[list["RoadSegment"]] = relationship(back_populates="road")


class RoadSegment(Base):
    __tablename__ = "road_segments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    road_id: Mapped[int] = mapped_column(ForeignKey("roads.id"), nullable=False, index=True)
    osm_way_id: Mapped[Optional[int]] = mapped_column(Integer, index=True)
    segment_name: Mapped[str] = mapped_column(String(200), nullable=False)
    highway_class: Mapped[str] = mapped_column(String(60), default="primary")
    length_m: Mapped[float] = mapped_column(Float, default=0.0)
    start_lat: Mapped[float] = mapped_column(Float, nullable=False)
    start_lon: Mapped[float] = mapped_column(Float, nullable=False)
    end_lat: Mapped[float] = mapped_column(Float, nullable=False)
    end_lon: Mapped[float] = mapped_column(Float, nullable=False)
    geojson_coords: Mapped[list] = mapped_column(JSON, default=list)
    geom: Mapped[Optional[str]] = mapped_column(SpatialGeometry("LINESTRING", 4326))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    road: Mapped["Road"] = relationship(back_populates="segments")


class Intersection(Base):
    __tablename__ = "intersections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    city_id: Mapped[int] = mapped_column(ForeignKey("cities.id"), nullable=False, index=True)
    area_id: Mapped[Optional[int]] = mapped_column(ForeignKey("areas.id"), index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    osm_node_id: Mapped[Optional[int]] = mapped_column(Integer, index=True)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    degree: Mapped[int] = mapped_column(Integer, default=2)
    degree_centrality: Mapped[Optional[float]] = mapped_column(Float)
    betweenness_centrality: Mapped[Optional[float]] = mapped_column(Float)
    geom: Mapped[Optional[str]] = mapped_column(SpatialGeometry("POINT", 4326))
    source: Mapped[str] = mapped_column(String(80), default="OpenStreetMap")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TrafficSignal(Base):
    __tablename__ = "traffic_signals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    city_id: Mapped[int] = mapped_column(ForeignKey("cities.id"), nullable=False, index=True)
    area_id: Mapped[Optional[int]] = mapped_column(ForeignKey("areas.id"), index=True)
    intersection_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    osm_node_id: Mapped[Optional[int]] = mapped_column(Integer, index=True)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    signal_type: Mapped[str] = mapped_column(String(80), default="OSM Traffic Signal")
    attributes_json: Mapped[dict] = mapped_column(JSON, default=dict)
    geom: Mapped[Optional[str]] = mapped_column(SpatialGeometry("POINT", 4326))
    source: Mapped[str] = mapped_column(String(120), default="OpenStreetMap")
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    publisher: Mapped[str] = mapped_column(String(160), nullable=False)
    source_platform: Mapped[str] = mapped_column(String(100), nullable=False)
    source_url: Mapped[Optional[str]] = mapped_column(Text)
    geographic_scope: Mapped[str] = mapped_column(String(160), default="Bengaluru, Karnataka, India")
    file_format: Mapped[str] = mapped_column(String(40), nullable=False)
    record_count: Mapped[int] = mapped_column(Integer, default=0)
    available_columns: Mapped[list] = mapped_column(JSON, default=list)
    data_period_start: Mapped[Optional[str]] = mapped_column(String(40))
    data_period_end: Mapped[Optional[str]] = mapped_column(String(40))
    license_info: Mapped[str] = mapped_column(String(160), default="Verify Upstream License")
    import_status: Mapped[str] = mapped_column(String(40), default="NOT_IMPORTED")
    data_quality_score: Mapped[Optional[float]] = mapped_column(Float)
    raw_file_path: Mapped[Optional[str]] = mapped_column(Text)
    cleaned_file_path: Mapped[Optional[str]] = mapped_column(Text)
    analytical_file_path: Mapped[Optional[str]] = mapped_column(Text)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class DatasetImportHistory(Base):
    __tablename__ = "dataset_import_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    records_read: Mapped[int] = mapped_column(Integer, default=0)
    records_cleaned: Mapped[int] = mapped_column(Integer, default=0)
    records_rejected: Mapped[int] = mapped_column(Integer, default=0)
    missing_values_count: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_rows_count: Mapped[int] = mapped_column(Integer, default=0)
    invalid_coords_count: Mapped[int] = mapped_column(Integer, default=0)
    quality_score: Mapped[float] = mapped_column(Float, default=0.0)
    transformations_log: Mapped[list] = mapped_column(JSON, default=list)
    profile_summary: Mapped[dict] = mapped_column(JSON, default=dict)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    imported_by: Mapped[str] = mapped_column(String(80), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TrafficObservation(Base):
    __tablename__ = "traffic_observations"
    __table_args__ = (
        Index("ix_traffic_obs_date_area", "observed_date", "area_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[Optional[int]] = mapped_column(ForeignKey("datasets.id"), index=True)
    area_id: Mapped[Optional[int]] = mapped_column(ForeignKey("areas.id"), index=True)
    road_id: Mapped[Optional[int]] = mapped_column(ForeignKey("roads.id"), index=True)
    observed_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    observed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True)
    area_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    road_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    traffic_volume: Mapped[int] = mapped_column(Integer, nullable=False)
    average_speed: Mapped[float] = mapped_column(Float, nullable=False)
    travel_time_index: Mapped[float] = mapped_column(Float, nullable=False)
    congestion_level: Mapped[float] = mapped_column(Float, nullable=False)
    road_capacity_utilization: Mapped[float] = mapped_column(Float, nullable=False)
    incident_reports: Mapped[int] = mapped_column(Integer, default=0)
    environmental_impact: Mapped[float] = mapped_column(Float, default=0.0)
    public_transport_usage: Mapped[float] = mapped_column(Float, default=0.0)
    traffic_signal_compliance: Mapped[float] = mapped_column(Float, default=0.0)
    parking_usage: Mapped[float] = mapped_column(Float, default=0.0)
    pedestrian_cyclist_count: Mapped[int] = mapped_column(Integer, default=0)
    weather_conditions: Mapped[str] = mapped_column(String(80), default="Unknown")
    roadwork_activity: Mapped[bool] = mapped_column(Boolean, default=False)
    congestion_category: Mapped[str] = mapped_column(String(20), default="MODERATE", index=True)
    data_mode: Mapped[str] = mapped_column(String(20), default="HISTORICAL", index=True)
    source: Mapped[str] = mapped_column(String(120), default="Kaggle: Banglore_traffic_Dataset")
    lat: Mapped[Optional[float]] = mapped_column(Float)
    lon: Mapped[Optional[float]] = mapped_column(Float)
    geom: Mapped[Optional[str]] = mapped_column(SpatialGeometry("POINT", 4326))


class TrafficVolume(Base):
    __tablename__ = "traffic_volume"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    observation_id: Mapped[Optional[int]] = mapped_column(ForeignKey("traffic_observations.id"), index=True)
    observed_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    area_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    road_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    vehicle_count: Mapped[int] = mapped_column(Integer, nullable=False)
    capacity_utilization: Mapped[float] = mapped_column(Float, nullable=False)
    density_score: Mapped[float] = mapped_column(Float, nullable=False)
    data_mode: Mapped[str] = mapped_column(String(20), default="HISTORICAL")
    source: Mapped[str] = mapped_column(String(120), nullable=False)


class CongestionRecord(Base):
    __tablename__ = "congestion_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    observation_id: Mapped[Optional[int]] = mapped_column(ForeignKey("traffic_observations.id"), index=True)
    observed_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    area_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    road_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    congestion_score: Mapped[float] = mapped_column(Float, nullable=False)
    average_speed: Mapped[float] = mapped_column(Float, nullable=False)
    travel_time_index: Mapped[float] = mapped_column(Float, nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    data_mode: Mapped[str] = mapped_column(String(20), default="HISTORICAL")
    source: Mapped[str] = mapped_column(String(120), nullable=False)


class AccidentRecord(Base):
    __tablename__ = "accident_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[Optional[int]] = mapped_column(ForeignKey("datasets.id"), index=True)
    area_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    location_text: Mapped[str] = mapped_column(String(255), nullable=False)
    occurred_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True)
    occurred_date: Mapped[Optional[date]] = mapped_column(Date, index=True)
    severity: Mapped[str] = mapped_column(String(40), default="UNKNOWN", index=True)
    fatalities: Mapped[int] = mapped_column(Integer, default=0)
    injuries: Mapped[int] = mapped_column(Integer, default=0)
    cause: Mapped[Optional[str]] = mapped_column(String(200))
    lat: Mapped[Optional[float]] = mapped_column(Float)
    lon: Mapped[Optional[float]] = mapped_column(Float)
    coordinate_precision: Mapped[str] = mapped_column(String(40), default="EXACT_SOURCE")
    geom: Mapped[Optional[str]] = mapped_column(SpatialGeometry("POINT", 4326))
    is_historical: Mapped[bool] = mapped_column(Boolean, default=True)
    source: Mapped[str] = mapped_column(String(160), nullable=False)
    raw_metadata: Mapped[dict] = mapped_column(JSON, default=dict)


class AccidentHotspot(Base):
    __tablename__ = "accident_hotspots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    hotspot_code: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    area_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    location_label: Mapped[str] = mapped_column(String(200), nullable=False)
    method: Mapped[str] = mapped_column(String(60), nullable=False)
    classification_label: Mapped[str] = mapped_column(
        String(80), default="HISTORICAL ACCIDENT CONCENTRATION"
    )
    record_count: Mapped[int] = mapped_column(Integer, default=0)
    severity_breakdown: Mapped[dict] = mapped_column(JSON, default=dict)
    exposure_adjusted_risk: Mapped[Optional[float]] = mapped_column(Float)
    exposure_note: Mapped[str] = mapped_column(Text, default="")
    center_lat: Mapped[float] = mapped_column(Float, nullable=False)
    center_lon: Mapped[float] = mapped_column(Float, nullable=False)
    radius_m: Mapped[float] = mapped_column(Float, default=500.0)
    data_period: Mapped[str] = mapped_column(String(100), default="Unknown")
    source: Mapped[str] = mapped_column(String(160), nullable=False)
    geom: Mapped[Optional[str]] = mapped_column(SpatialGeometry("POINT", 4326))
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TrafficViolation(Base):
    __tablename__ = "traffic_violations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[Optional[int]] = mapped_column(ForeignKey("datasets.id"), index=True)
    area_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    violation_category: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    violation_count: Mapped[int] = mapped_column(Integer, default=1)
    fine_amount_inr: Mapped[Optional[float]] = mapped_column(Float)
    recorded_date: Mapped[Optional[date]] = mapped_column(Date, index=True)
    month_label: Mapped[Optional[str]] = mapped_column(String(30))
    geographic_precision: Mapped[str] = mapped_column(String(40), default="AREA_LEVEL")
    lat: Mapped[Optional[float]] = mapped_column(Float)
    lon: Mapped[Optional[float]] = mapped_column(Float)
    geom: Mapped[Optional[str]] = mapped_column(SpatialGeometry("POINT", 4326))
    source: Mapped[str] = mapped_column(String(160), nullable=False)


class WeatherObservation(Base):
    __tablename__ = "weather_observations"
    __table_args__ = (
        UniqueConstraint("observed_at", "lat", "lon", "source", name="uq_weather_obs"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    observed_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    temperature_c: Mapped[Optional[float]] = mapped_column(Float)
    precipitation_mm: Mapped[Optional[float]] = mapped_column(Float)
    wind_speed_kmh: Mapped[Optional[float]] = mapped_column(Float)
    weather_code: Mapped[Optional[int]] = mapped_column(Integer)
    weather_label: Mapped[str] = mapped_column(String(60), default="Unknown")
    is_forecast_or_current: Mapped[bool] = mapped_column(Boolean, default=True)
    source: Mapped[str] = mapped_column(String(120), default="Open-Meteo API")


class ModelRegistry(Base):
    __tablename__ = "model_registry"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    model_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    task_name: Mapped[str] = mapped_column(String(120), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(120), nullable=False)
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    artifact_path: Mapped[str] = mapped_column(Text, nullable=False)
    feature_columns: Mapped[list] = mapped_column(JSON, default=list)
    target_column: Mapped[Optional[str]] = mapped_column(String(120))
    train_rows: Mapped[int] = mapped_column(Integer, default=0)
    test_rows: Mapped[int] = mapped_column(Integer, default=0)
    split_strategy: Mapped[str] = mapped_column(String(160), default="chronological")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ModelMetric(Base):
    __tablename__ = "model_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    model_id: Mapped[int] = mapped_column(ForeignKey("model_registry.id"), nullable=False, index=True)
    metric_name: Mapped[str] = mapped_column(String(60), nullable=False)
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    details_json: Mapped[Optional[dict]] = mapped_column(JSON)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PredictionResult(Base):
    __tablename__ = "prediction_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    model_id: Mapped[int] = mapped_column(ForeignKey("model_registry.id"), nullable=False, index=True)
    task_name: Mapped[str] = mapped_column(String(120), nullable=False)
    area_name: Mapped[str] = mapped_column(String(160), nullable=False)
    road_name: Mapped[str] = mapped_column(String(200), nullable=False)
    target_date: Mapped[str] = mapped_column(String(40), nullable=False)
    predicted_value: Mapped[str] = mapped_column(String(120), nullable=False)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float)
    details_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TrafficIncident(Base):
    __tablename__ = "traffic_incidents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    location: Mapped[str] = mapped_column(String(200), nullable=False)
    area_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="OPEN", index=True)
    data_mode: Mapped[str] = mapped_column(String(20), default="HISTORICAL", index=True)
    is_historical: Mapped[bool] = mapped_column(Boolean, default=True)
    lat: Mapped[Optional[float]] = mapped_column(Float)
    lon: Mapped[Optional[float]] = mapped_column(Float)
    geom: Mapped[Optional[str]] = mapped_column(SpatialGeometry("POINT", 4326))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    acknowledged_by: Mapped[Optional[str]] = mapped_column(String(80))
    resolved_by: Mapped[Optional[str]] = mapped_column(String(80))
    notes: Mapped[Optional[str]] = mapped_column(Text)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    resource: Mapped[str] = mapped_column(String(120), nullable=False)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    ip_address: Mapped[Optional[str]] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ApplicationSetting(Base):
    __tablename__ = "application_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    setting_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    setting_value: Mapped[dict] = mapped_column(JSON, default=dict)
    category: Mapped[str] = mapped_column(String(60), default="general")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class DataSourceConfiguration(Base):
    __tablename__ = "data_source_configurations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    platform: Mapped[str] = mapped_column(String(80), nullable=False)
    source_type: Mapped[str] = mapped_column(String(60), nullable=False)
    endpoint_or_url: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(40), default="PENDING")
    status_reason: Mapped[Optional[str]] = mapped_column(Text)
    license_info: Mapped[str] = mapped_column(String(160), default="Verify Upstream")
    supports_live: Mapped[bool] = mapped_column(Boolean, default=False)
    last_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
