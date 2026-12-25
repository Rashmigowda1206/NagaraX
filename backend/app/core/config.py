from functools import lru_cache
import os
from pathlib import Path
import shutil
from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]
BASE_DIR = Path(__file__).resolve().parents[3]


def _resolve_seed_dir() -> Optional[Path]:
    for candidate in (BACKEND_DIR / "runtime_seed", BASE_DIR / "data"):
        if (candidate / "trafficiq_local.db").exists():
            return candidate
    for candidate in (BASE_DIR / "data", BACKEND_DIR / "runtime_seed"):
        if candidate.exists():
            return candidate
    return None


def _is_writable_dir(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def _sync_seed_to_writable(seed_dir: Optional[Path], target_dir: Path) -> None:
    if not seed_dir or not seed_dir.exists():
        return
    target_dir.mkdir(parents=True, exist_ok=True)
    seed_db = seed_dir / "trafficiq_local.db"
    target_db = target_dir / "trafficiq_local.db"
    if seed_db.exists() and not target_db.exists():
        tmp_db = target_dir / ".trafficiq_local.db.tmp"
        shutil.copy2(seed_db, tmp_db)
        tmp_db.replace(target_db)

    seed_models = seed_dir / "models"
    target_models = target_dir / "models"
    if seed_models.exists():
        target_models.mkdir(parents=True, exist_ok=True)
        for jf in seed_models.glob("*.joblib"):
            dest = target_models / jf.name
            if not dest.exists():
                shutil.copy2(jf, dest)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "TrafficIQ – Bengaluru Smart City Traffic Intelligence Command Centre"
    app_short_name: str = "TRAFFICIQ"
    environment: str = "development"
    timezone: str = "Asia/Kolkata"

    # City defaults - strictly locked to Bengaluru, Karnataka, India
    city_name: str = "Bengaluru"
    state_name: str = "Karnataka"
    country_name: str = "India"
    default_lat: float = 12.9716
    default_lon: float = 77.5946
    default_zoom: float = 11.2
    # Bengaluru Metropolitan Region bounding box (south, west, north, east)
    bbox_south: float = 12.7340
    bbox_west: float = 77.3790
    bbox_north: float = 13.2350
    bbox_east: float = 77.8820

    # Database: defaults to local SQLite spatial runtime unless DATABASE_URL is overridden to PostgreSQL/PostGIS
    database_url: str = Field(
        default=f"sqlite:///{(BASE_DIR / 'data' / 'trafficiq_local.db').as_posix()}"
    )
    redis_url: Optional[str] = None

    # Security
    jwt_secret_key: str = "nagarax-trafficiq-dev-secret-change-in-production-2026"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 720

    # External APIs (never hardcoded secrets)
    tomtom_api_key: Optional[str] = None
    kaggle_username: Optional[str] = None
    kaggle_key: Optional[str] = None

    # Storage paths
    seed_dir: Optional[Path] = _resolve_seed_dir()
    data_dir: Path = BASE_DIR / "data"
    raw_dir: Path = BASE_DIR / "data" / "raw"
    cleaned_dir: Path = BASE_DIR / "data" / "cleaned"
    analytical_dir: Path = BASE_DIR / "data" / "analytical"
    uploads_dir: Path = BASE_DIR / "data" / "uploads"
    models_dir: Path = BASE_DIR / "data" / "models"
    reports_dir: Path = BASE_DIR / "data" / "reports"

    # Configurable congestion thresholds (score 0-100)
    threshold_moderate: float = 35.0
    threshold_heavy: float = 65.0
    threshold_severe: float = 85.0


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    seed = _resolve_seed_dir()
    s.seed_dir = seed

    is_serverless = bool(os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"))
    use_tmp = is_serverless or not _is_writable_dir(s.data_dir)
    if use_tmp:
        writable_root = Path("/tmp/nagarax_data")
        _sync_seed_to_writable(seed, writable_root)
        s.data_dir = writable_root
        s.raw_dir = writable_root / "raw"
        s.cleaned_dir = writable_root / "cleaned"
        s.analytical_dir = writable_root / "analytical"
        s.uploads_dir = writable_root / "uploads"
        s.models_dir = writable_root / "models"
        s.reports_dir = writable_root / "reports"
        if not os.environ.get("DATABASE_URL"):
            s.database_url = f"sqlite:///{(writable_root / 'trafficiq_local.db').as_posix()}"

    for p in (
        s.data_dir,
        s.raw_dir,
        s.cleaned_dir,
        s.analytical_dir,
        s.uploads_dir,
        s.models_dir,
        s.reports_dir,
    ):
        p.mkdir(parents=True, exist_ok=True)
    return s
