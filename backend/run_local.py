"""Local Windows Python 3.13 runner that safely wires backend and .venv site-packages."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
VENV_SITE = ROOT / ".venv" / "Lib" / "site-packages"

if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
if VENV_SITE.exists() and str(VENV_SITE) not in sys.path:
    sys.path.append(str(VENV_SITE))


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "server"
    if cmd == "bootstrap":
        import json
        print("Importing bootstrap modules...", flush=True)
        from app.bootstrap import bootstrap_all
        from app.db.session import SessionLocal
        from app.ml.ml_pipeline import train_all_models

        print("Running Bengaluru OSM + Kaggle + Open-Meteo bootstrap...", flush=True)
        res = bootstrap_all(force_refresh=False)
        print("Bootstrap result:", json.dumps(res, indent=2, default=str), flush=True)

        db = SessionLocal()
        try:
            print("Training all 4 ML model families...", flush=True)
            ml_res = train_all_models(db)
            print("ML Training result:", json.dumps(ml_res, indent=2, default=str), flush=True)
        finally:
            db.close()
    elif cmd == "test":
        import pytest
        raise SystemExit(pytest.main(["-v", str(BACKEND / "tests")]))
    else:
        import uvicorn
        uvicorn.run("app.main:app", host="127.0.0.1", port=8000, log_level="info")


if __name__ == "__main__":
    main()
