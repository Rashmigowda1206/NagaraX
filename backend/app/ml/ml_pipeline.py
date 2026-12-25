from __future__ import annotations

import math
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN, KMeans
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (
    GradientBoostingClassifier,
    GradientBoostingRegressor,
    HistGradientBoostingClassifier,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
    root_mean_squared_error,
    silhouette_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import AccidentRecord, ModelMetric, ModelRegistry, PredictionResult, TrafficObservation

settings = get_settings()
_RETRAIN_LOCK = threading.Lock()


def _load_traffic_dataframe(db: Session) -> pd.DataFrame:
    rows = (
        db.query(TrafficObservation)
        .filter(TrafficObservation.data_mode == "HISTORICAL")
        .order_by(TrafficObservation.observed_date.asc(), TrafficObservation.id.asc())
        .all()
    )
    if not rows:
        raise ValueError("No historical traffic observations available to train ML models.")

    df = pd.DataFrame(
        [
            {
                "observed_date": r.observed_date,
                "area_name": r.area_name,
                "road_name": r.road_name,
                "traffic_volume": r.traffic_volume,
                "average_speed": r.average_speed,
                "travel_time_index": r.travel_time_index,
                "congestion_level": r.congestion_level,
                "road_capacity_utilization": r.road_capacity_utilization,
                "incident_reports": r.incident_reports,
                "weather_conditions": r.weather_conditions,
                "roadwork_activity": int(bool(r.roadwork_activity)),
                "congestion_category": r.congestion_category,
                "lat": r.lat or settings.default_lat,
                "lon": r.lon or settings.default_lon,
            }
            for r in rows
        ]
    )
    df["observed_date"] = pd.to_datetime(df["observed_date"])
    df = df.sort_values(["observed_date", "area_name", "road_name"]).reset_index(drop=True)
    df["day_of_week"] = df["observed_date"].dt.dayofweek
    df["month"] = df["observed_date"].dt.month
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
    df["day_of_year"] = df["observed_date"].dt.dayofyear

    # Strictly causal lagged road-level features (shift(1) prevents data leakage)
    grp = df.groupby(["area_name", "road_name"], sort=False)
    df["lag1_volume"] = grp["traffic_volume"].shift(1)
    df["roll7_volume"] = grp["traffic_volume"].transform(lambda s: s.shift(1).rolling(7, min_periods=1).mean())
    df["roll7_congestion"] = grp["congestion_level"].transform(lambda s: s.shift(1).rolling(7, min_periods=1).mean())
    df["roll7_speed"] = grp["average_speed"].transform(lambda s: s.shift(1).rolling(7, min_periods=1).mean())

    for col in ["lag1_volume", "roll7_volume", "roll7_congestion", "roll7_speed"]:
        df[col] = df[col].bfill().fillna(df[col].median())

    return df


def _chronological_split(df: pd.DataFrame, train_frac: float = 0.8) -> tuple[pd.DataFrame, pd.DataFrame]:
    unique_dates = sorted(df["observed_date"].unique())
    if len(unique_dates) < 5:
        cut = max(1, int(len(df) * train_frac))
        return df.iloc[:cut].copy(), df.iloc[cut:].copy()
    cut_idx = max(1, int(len(unique_dates) * train_frac))
    cutoff_date = unique_dates[min(cut_idx, len(unique_dates) - 1)]
    train_df = df[df["observed_date"] < cutoff_date].copy()
    test_df = df[df["observed_date"] >= cutoff_date].copy()
    if train_df.empty or test_df.empty:
        cut = max(1, int(len(df) * train_frac))
        return df.iloc[:cut].copy(), df.iloc[cut:].copy()
    return train_df, test_df


def _build_preprocessor(cat_cols: list[str], num_cols: list[str]) -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols),
            ("num", StandardScaler(), num_cols),
        ]
    )


def _register_model(
    db: Session,
    model_key: str,
    task_name: str,
    algorithm: str,
    version: str,
    artifact_path: Path,
    feature_columns: list[str],
    target_column: Optional[str],
    train_rows: int,
    test_rows: int,
    split_strategy: str,
    metrics: dict[str, tuple[float, Optional[dict]]],
    is_active: bool = True,
    notes: str = "",
) -> ModelRegistry:
    if is_active:
        db.query(ModelRegistry).filter(
            ModelRegistry.model_key == model_key, ModelRegistry.is_active.is_(True)
        ).update({"is_active": False})

    rec = ModelRegistry(
        model_key=model_key,
        task_name=task_name,
        algorithm=algorithm,
        version=version,
        artifact_path=str(artifact_path),
        feature_columns=feature_columns,
        target_column=target_column,
        train_rows=train_rows,
        test_rows=test_rows,
        split_strategy=split_strategy,
        is_active=is_active,
        notes=notes,
    )
    db.add(rec)
    db.flush()

    for m_name, (m_val, details) in metrics.items():
        if m_val is None or (isinstance(m_val, float) and math.isnan(m_val)):
            continue
        db.add(
            ModelMetric(
                model_id=rec.id,
                metric_name=m_name,
                metric_value=round(float(m_val), 4),
                details_json=details,
            )
        )
    return rec


def train_all_models(db: Session) -> dict[str, Any]:
    """
    Train and evaluate all 4 required ML families using chronological splits,
    Joblib persistence, and full metric recording in model_registry / model_metrics.
    """
    df = _load_traffic_dataframe(db)
    train_df, test_df = _chronological_split(df, 0.8)
    ts_ver = datetime.now(timezone.utc).strftime("v%Y%m%d_%H%M%S")

    cat_cols = ["area_name", "road_name", "weather_conditions"]
    num_cols = [
        "roadwork_activity",
        "day_of_week",
        "month",
        "is_weekend",
        "day_of_year",
        "lag1_volume",
        "roll7_volume",
        "roll7_congestion",
        "roll7_speed",
    ]
    features = cat_cols + num_cols
    X_train, y_vol_train = train_df[features], train_df["traffic_volume"]
    X_test, y_vol_test = test_df[features], test_df["traffic_volume"]

    results_summary: dict[str, Any] = {}

    # ------------------------------------------------------------------
    # MODEL 1: TRAFFIC VOLUME PREDICTION (Regression)
    # ------------------------------------------------------------------
    _jobs = 1 if os.environ.get("VERCEL") else -1
    vol_candidates = {
        "LinearRegression": LinearRegression(),
        "RandomForestRegressor": RandomForestRegressor(n_estimators=90, max_depth=12, random_state=42, n_jobs=_jobs),
        "GradientBoostingRegressor": GradientBoostingRegressor(n_estimators=100, max_depth=4, random_state=42),
    }
    vol_evals = []
    best_vol_name, best_vol_rmse, best_vol_pipe = None, float("inf"), None
    for algo_name, est in vol_candidates.items():
        pipe = Pipeline([("prep", _build_preprocessor(cat_cols, num_cols)), ("model", est)])
        pipe.fit(X_train, y_vol_train)
        preds = pipe.predict(X_test)
        mae = float(mean_absolute_error(y_vol_test, preds))
        rmse = float(root_mean_squared_error(y_vol_test, preds))
        r2 = float(r2_score(y_vol_test, preds))
        vol_evals.append((algo_name, pipe, {"MAE": (mae, None), "RMSE": (rmse, None), "R2": (r2, None)}))
        if rmse < best_vol_rmse:
            best_vol_rmse = rmse
            best_vol_name = algo_name
            best_vol_pipe = pipe

    for algo_name, pipe, m_dict in vol_evals:
        is_best = algo_name == best_vol_name
        art_path = settings.models_dir / f"volume_{algo_name}_{ts_ver}.joblib"
        joblib.dump({"pipeline": pipe, "features": features, "residual_std": best_vol_rmse}, art_path)
        _register_model(
            db,
            model_key="traffic_volume_prediction",
            task_name="Traffic Volume Prediction",
            algorithm=algo_name,
            version=ts_ver,
            artifact_path=art_path,
            feature_columns=features,
            target_column="traffic_volume",
            train_rows=len(train_df),
            test_rows=len(test_df),
            split_strategy="Chronological 80/20 split with causal shift(1) lags",
            metrics=m_dict,
            is_active=is_best,
            notes=f"{'Selected active winner (lowest RMSE)' if is_best else 'Benchmark candidate'}.",
        )
    results_summary["traffic_volume"] = {
        "best_model": best_vol_name,
        "candidates": [{a: {k: round(v[0], 4) for k, v in m.items()}} for a, _, m in vol_evals],
    }

    # ------------------------------------------------------------------
    # MODEL 2: CONGESTION LEVEL CLASSIFICATION
    # ------------------------------------------------------------------
    labels_ordered = sorted(df["congestion_category"].unique().tolist())
    label_to_int = {lbl: idx for idx, lbl in enumerate(labels_ordered)}
    int_to_label = {idx: lbl for lbl, idx in label_to_int.items()}
    y_cong_train = train_df["congestion_category"].map(label_to_int)
    y_cong_test = test_df["congestion_category"].map(label_to_int)

    cong_candidates = {
        "RandomForestClassifier": RandomForestClassifier(
            n_estimators=100, max_depth=12, class_weight="balanced", random_state=42, n_jobs=_jobs
        ),
        "GradientBoostingClassifier": GradientBoostingClassifier(n_estimators=90, max_depth=3, random_state=42),
        "HistGradientBoostingClassifier": HistGradientBoostingClassifier(
            max_iter=120, max_depth=6, learning_rate=0.08, class_weight="balanced", random_state=42
        ),
    }
    try:
        if os.environ.get("ENABLE_XGBOOST", "0") == "1":
            from xgboost import XGBClassifier
            cong_candidates["XGBClassifier"] = XGBClassifier(
                n_estimators=90,
                max_depth=4,
                learning_rate=0.08,
                eval_metric="mlogloss",
                random_state=42,
            )
    except Exception:
        pass
    cong_evals = []
    best_cong_name, best_cong_f1 = None, -1.0
    for algo_name, est in cong_candidates.items():
        pipe = Pipeline([("prep", _build_preprocessor(cat_cols, num_cols)), ("model", est)])
        pipe.fit(X_train, y_cong_train)
        preds = pipe.predict(X_test)
        acc = float(accuracy_score(y_cong_test, preds))
        prec = float(precision_score(y_cong_test, preds, average="weighted", zero_division=0))
        rec = float(recall_score(y_cong_test, preds, average="weighted", zero_division=0))
        f1 = float(f1_score(y_cong_test, preds, average="weighted", zero_division=0))
        cm = confusion_matrix(y_cong_test, preds, labels=list(range(len(labels_ordered)))).tolist()
        m_dict = {
            "Accuracy": (acc, None),
            "Precision": (prec, None),
            "Recall": (rec, None),
            "F1_Score": (f1, {"labels": labels_ordered, "confusion_matrix": cm}),
        }
        cong_evals.append((algo_name, pipe, m_dict))
        if f1 > best_cong_f1:
            best_cong_f1 = f1
            best_cong_name = algo_name

    for algo_name, pipe, m_dict in cong_evals:
        is_best = algo_name == best_cong_name
        art_path = settings.models_dir / f"congestion_{algo_name}_{ts_ver}.joblib"
        joblib.dump({"pipeline": pipe, "features": features, "int_to_label": int_to_label}, art_path)
        _register_model(
            db,
            model_key="congestion_prediction",
            task_name="Congestion Category Prediction",
            algorithm=algo_name,
            version=ts_ver,
            artifact_path=art_path,
            feature_columns=features,
            target_column="congestion_category",
            train_rows=len(train_df),
            test_rows=len(test_df),
            split_strategy="Chronological 80/20 split with class balancing",
            metrics=m_dict,
            is_active=is_best,
            notes=f"{'Selected active winner (highest weighted F1)' if is_best else 'Benchmark candidate'}.",
        )
    results_summary["congestion_prediction"] = {
        "best_model": best_cong_name,
        "labels": labels_ordered,
        "candidates": [{a: {k: round(v[0], 4) for k, v in m.items()}} for a, _, m in cong_evals],
    }

    # ------------------------------------------------------------------
    # MODEL 3: ACCIDENT / INCIDENT SEVERITY CLASSIFICATION
    # Uses OpenCity AccidentRecord severity labels if >= 40 multi-class rows exist;
    # otherwise uses Kaggle Incident Reports >=2 proxy with transparent documentation.
    # ------------------------------------------------------------------
    acc_rows = db.query(AccidentRecord).filter(AccidentRecord.severity != "UNKNOWN").all()
    use_opencity_acc = False
    if len(acc_rows) >= 40:
        sev_set = {a.severity for a in acc_rows}
        if len(sev_set) >= 2:
            use_opencity_acc = True

    if use_opencity_acc:
        acc_df = pd.DataFrame(
            [
                {
                    "area_name": a.area_name,
                    "road_name": a.location_text,
                    "weather_conditions": "Unknown",
                    "roadwork_activity": 0,
                    "day_of_week": a.occurred_date.weekday() if a.occurred_date else 0,
                    "month": a.occurred_date.month if a.occurred_date else 1,
                    "is_weekend": int((a.occurred_date.weekday() >= 5) if a.occurred_date else 0),
                    "day_of_year": a.occurred_date.timetuple().tm_yday if a.occurred_date else 1,
                    "lag1_volume": 0.0,
                    "roll7_volume": 0.0,
                    "roll7_congestion": 0.0,
                    "roll7_speed": 0.0,
                    "target_sev": a.severity,
                    "observed_date": pd.to_datetime(a.occurred_date or datetime(2024, 1, 1).date()),
                }
                for a in acc_rows
            ]
        ).sort_values("observed_date")
        tr_sev, te_sev = _chronological_split(acc_df, 0.8)
        sev_classes = sorted(acc_df["target_sev"].unique().tolist())
        sev_map = {s: i for i, s in enumerate(sev_classes)}
        y_sev_train = tr_sev["target_sev"].map(sev_map)
        y_sev_test = te_sev["target_sev"].map(sev_map)
        X_sev_tr, X_sev_te = tr_sev[features], te_sev[features]
        sev_note_prefix = "Trained on uploaded OpenCity/BTP AccidentRecord severity labels."
        sev_target_col = "severity"
    else:
        sev_classes = ["LOW_INCIDENT_DAY", "ELEVATED_INCIDENT_DAY"]
        y_sev_train = (train_df["incident_reports"] >= 2).astype(int)
        y_sev_test = (test_df["incident_reports"] >= 2).astype(int)
        X_sev_tr, X_sev_te = X_train, X_test
        sev_note_prefix = (
            "Proxy task (Incident Reports >= 2 vs < 2) trained on Kaggle historical observations because "
            "OpenCity BTP crash severity CSV has not yet been uploaded. Does NOT predict exact future accidents."
        )
        sev_target_col = "incident_reports >= 2 (proxy)"

    sev_candidates = {
        "LogisticRegression": LogisticRegression(max_iter=500, class_weight="balanced", random_state=42),
        "RandomForestClassifier": RandomForestClassifier(
            n_estimators=90, max_depth=10, class_weight="balanced", random_state=42, n_jobs=_jobs
        ),
        "GradientBoostingClassifier": GradientBoostingClassifier(n_estimators=80, max_depth=3, random_state=42),
    }
    sev_evals = []
    best_sev_name, best_sev_f1 = None, -1.0
    for algo_name, est in sev_candidates.items():
        pipe = Pipeline([("prep", _build_preprocessor(cat_cols, num_cols)), ("model", est)])
        pipe.fit(X_sev_tr, y_sev_train)
        preds = pipe.predict(X_sev_te)
        prec = float(precision_score(y_sev_test, preds, average="weighted", zero_division=0))
        rec = float(recall_score(y_sev_test, preds, average="weighted", zero_division=0))
        f1 = float(f1_score(y_sev_test, preds, average="weighted", zero_division=0))
        roc = None
        if len(sev_classes) == 2 and hasattr(pipe, "predict_proba") and len(set(y_sev_test)) == 2:
            probs = pipe.predict_proba(X_sev_te)[:, 1]
            roc = float(roc_auc_score(y_sev_test, probs))
        cm = confusion_matrix(y_sev_test, preds, labels=list(range(len(sev_classes)))).tolist()
        m_dict: dict[str, tuple[float, Optional[dict]]] = {
            "Precision": (prec, None),
            "Recall": (rec, None),
            "F1_Score": (f1, {"labels": sev_classes, "confusion_matrix": cm}),
        }
        if roc is not None:
            m_dict["ROC_AUC"] = (roc, None)
        sev_evals.append((algo_name, pipe, m_dict))
        if f1 > best_sev_f1:
            best_sev_f1 = f1
            best_sev_name = algo_name

    for algo_name, pipe, m_dict in sev_evals:
        is_best = algo_name == best_sev_name
        art_path = settings.models_dir / f"severity_{algo_name}_{ts_ver}.joblib"
        joblib.dump({"pipeline": pipe, "features": features, "classes": sev_classes}, art_path)
        _register_model(
            db,
            model_key="accident_severity_classification",
            task_name="Accident / Incident Severity Classification",
            algorithm=algo_name,
            version=ts_ver,
            artifact_path=art_path,
            feature_columns=features,
            target_column=sev_target_col,
            train_rows=len(X_sev_tr),
            test_rows=len(X_sev_te),
            split_strategy="Chronological 80/20 split with class balancing",
            metrics=m_dict,
            is_active=is_best,
            notes=f"{sev_note_prefix} {'Active winner.' if is_best else 'Benchmark.'}",
        )
    results_summary["accident_severity"] = {
        "best_model": best_sev_name,
        "target": sev_target_col,
        "candidates": [{a: {k: round(v[0], 4) for k, v in m.items()}} for a, _, m in sev_evals],
    }

    # ------------------------------------------------------------------
    # MODEL 4: TRAFFIC PATTERN CLUSTERING (K-Means + DBSCAN)
    # ------------------------------------------------------------------
    cluster_cols = [
        "traffic_volume",
        "average_speed",
        "congestion_level",
        "road_capacity_utilization",
        "travel_time_index",
        "lat",
        "lon",
    ]
    scaler = StandardScaler()
    X_clust = scaler.fit_transform(df[cluster_cols])
    sample_idx = np.linspace(0, len(X_clust) - 1, min(2000, len(X_clust)), dtype=int)

    kmeans = KMeans(n_clusters=4, n_init=10, random_state=42)
    km_labels = kmeans.fit_predict(X_clust)
    km_sil = float(silhouette_score(X_clust[sample_idx], km_labels[sample_idx]))
    df_km = df.copy()
    df_km["cluster"] = km_labels
    km_profiles = (
        df_km.groupby("cluster")[["traffic_volume", "average_speed", "congestion_level"]]
        .mean()
        .round(2)
        .to_dict(orient="index")
    )
    km_path = settings.models_dir / f"clustering_KMeans_{ts_ver}.joblib"
    joblib.dump({"scaler": scaler, "model": kmeans, "columns": cluster_cols, "profiles": km_profiles}, km_path)
    _register_model(
        db,
        model_key="traffic_pattern_clustering",
        task_name="Traffic Pattern Clustering",
        algorithm="KMeans (k=4)",
        version=ts_ver,
        artifact_path=km_path,
        feature_columns=cluster_cols,
        target_column=None,
        train_rows=len(df),
        test_rows=0,
        split_strategy="Unsupervised full-dataset clustering",
        metrics={"Silhouette_Score": (km_sil, {"cluster_profiles": km_profiles})},
        is_active=True,
        notes="Segments Bengaluru traffic observations into 4 operational regimes.",
    )

    dbscan = DBSCAN(eps=1.15, min_samples=15)
    db_labels = dbscan.fit_predict(X_clust[sample_idx])
    unique_db = set(db_labels) - {-1}
    db_sil = float(silhouette_score(X_clust[sample_idx], db_labels)) if len(unique_db) >= 2 else 0.0
    db_path = settings.models_dir / f"clustering_DBSCAN_{ts_ver}.joblib"
    joblib.dump({"scaler": scaler, "model": dbscan, "columns": cluster_cols}, db_path)
    _register_model(
        db,
        model_key="traffic_pattern_clustering",
        task_name="Traffic Pattern Clustering",
        algorithm="DBSCAN",
        version=ts_ver,
        artifact_path=db_path,
        feature_columns=cluster_cols,
        target_column=None,
        train_rows=len(sample_idx),
        test_rows=0,
        split_strategy="Unsupervised density-based clustering (sampled 2,000 pts)",
        metrics={
            "Silhouette_Score": (db_sil, {"clusters_found": len(unique_db), "noise_points": int(sum(db_labels == -1))})
        },
        is_active=False,
        notes="Density-based outlier & spatial regime clustering.",
    )
    results_summary["clustering"] = {"kmeans_silhouette": round(km_sil, 4), "kmeans_profiles": km_profiles, "dbscan_clusters": len(unique_db)}

    db.commit()
    return results_summary


def _resolve_model_artifact(stored_path: str) -> Path:
    direct = Path(stored_path)
    if direct.exists():
        return direct
    filename = stored_path.replace("\\", "/").split("/")[-1]
    candidates = [settings.models_dir / filename]
    if settings.seed_dir:
        candidates.append(settings.seed_dir / "models" / filename)
    for cand in candidates:
        if cand.exists():
            return cand
    return direct


def predict_traffic_scenario(
    db: Session,
    area_name: str,
    road_name: str,
    target_date_str: str,
    weather_conditions: str = "Clear",
    roadwork_activity: bool = False,
) -> dict[str, Any]:
    """Run saved active Joblib models to predict volume, congestion level, and elevated-incident risk."""
    vol_rec = (
        db.query(ModelRegistry)
        .filter(ModelRegistry.model_key == "traffic_volume_prediction", ModelRegistry.is_active.is_(True))
        .order_by(ModelRegistry.trained_at.desc())
        .first()
    )
    cong_rec = (
        db.query(ModelRegistry)
        .filter(ModelRegistry.model_key == "congestion_prediction", ModelRegistry.is_active.is_(True))
        .order_by(ModelRegistry.trained_at.desc())
        .first()
    )
    sev_rec = (
        db.query(ModelRegistry)
        .filter(ModelRegistry.model_key == "accident_severity_classification", ModelRegistry.is_active.is_(True))
        .order_by(ModelRegistry.trained_at.desc())
        .first()
    )
    if not vol_rec or not cong_rec:
        raise ValueError("Trained models not found. Run ML training first.")

    target_dt = pd.to_datetime(target_date_str)
    # Use historical baseline averages for that road as causal context
    hist = (
        db.query(TrafficObservation)
        .filter(TrafficObservation.road_name == road_name)
        .order_by(TrafficObservation.observed_date.desc())
        .limit(7)
        .all()
    )
    if not hist:
        hist = db.query(TrafficObservation).filter(TrafficObservation.area_name == area_name).limit(7).all()
    if not hist:
        hist = db.query(TrafficObservation).limit(7).all()

    lag1_vol = float(hist[0].traffic_volume) if hist else 25000.0
    roll7_vol = float(np.mean([h.traffic_volume for h in hist])) if hist else 25000.0
    roll7_cong = float(np.mean([h.congestion_level for h in hist])) if hist else 65.0
    roll7_spd = float(np.mean([h.average_speed for h in hist])) if hist else 35.0

    X_in = pd.DataFrame(
        [
            {
                "area_name": area_name,
                "road_name": road_name,
                "weather_conditions": weather_conditions,
                "roadwork_activity": int(roadwork_activity),
                "day_of_week": int(target_dt.dayofweek),
                "month": int(target_dt.month),
                "is_weekend": int(target_dt.dayofweek >= 5),
                "day_of_year": int(target_dt.dayofyear),
                "lag1_volume": lag1_vol,
                "roll7_volume": roll7_vol,
                "roll7_congestion": roll7_cong,
                "roll7_speed": roll7_spd,
            }
        ]
    )

    def _run_inference(v_rec: ModelRegistry, c_rec: ModelRegistry, s_rec: Optional[ModelRegistry]):
        vol_bundle = joblib.load(_resolve_model_artifact(v_rec.artifact_path))
        p_vol = max(0, int(round(float(vol_bundle["pipeline"].predict(X_in)[0]))))
        r_std = float(vol_bundle.get("residual_std", 4000.0))
        v_conf = round(max(0.15, min(0.98, 1.0 - (r_std / max(p_vol, 1)))), 3)

        cong_bundle = joblib.load(_resolve_model_artifact(c_rec.artifact_path))
        c_idx = int(cong_bundle["pipeline"].predict(X_in)[0])
        c_label = cong_bundle["int_to_label"].get(c_idx, "ORANGE")
        c_conf = None
        if hasattr(cong_bundle["pipeline"], "predict_proba"):
            c_probs = cong_bundle["pipeline"].predict_proba(X_in)[0]
            c_conf = round(float(np.max(c_probs)), 3)

        s_label, s_conf = "N/A", None
        if s_rec:
            sev_bundle = joblib.load(_resolve_model_artifact(s_rec.artifact_path))
            s_idx = int(sev_bundle["pipeline"].predict(X_in)[0])
            classes = sev_bundle.get("classes", ["LOW", "ELEVATED"])
            s_label = classes[s_idx] if s_idx < len(classes) else str(s_idx)
            if hasattr(sev_bundle["pipeline"], "predict_proba"):
                s_conf = round(float(np.max(sev_bundle["pipeline"].predict_proba(X_in)[0])), 3)

        return p_vol, r_std, v_conf, c_label, c_conf, s_label, s_conf

    try:
        pred_volume, res_std, vol_conf, cong_label, cong_conf, sev_label, sev_conf = _run_inference(
            vol_rec, cong_rec, sev_rec
        )
    except Exception:
        # Cross-version sklearn pickle (e.g. TypeError/AttributeError) or missing artifact recovery:
        # serialize one-time in-container retraining into writable /tmp models_dir and retry.
        with _RETRAIN_LOCK:
            vol_rec = (
                db.query(ModelRegistry)
                .filter(ModelRegistry.model_key == "traffic_volume_prediction", ModelRegistry.is_active.is_(True))
                .order_by(ModelRegistry.trained_at.desc())
                .first()
            )
            try:
                cong_rec = (
                    db.query(ModelRegistry)
                    .filter(ModelRegistry.model_key == "congestion_prediction", ModelRegistry.is_active.is_(True))
                    .order_by(ModelRegistry.trained_at.desc())
                    .first()
                )
                sev_rec = (
                    db.query(ModelRegistry)
                    .filter(ModelRegistry.model_key == "accident_severity_classification", ModelRegistry.is_active.is_(True))
                    .order_by(ModelRegistry.trained_at.desc())
                    .first()
                )
                pred_volume, res_std, vol_conf, cong_label, cong_conf, sev_label, sev_conf = _run_inference(
                    vol_rec, cong_rec, sev_rec
                )
            except Exception:
                train_all_models(db)
                vol_rec = (
                    db.query(ModelRegistry)
                    .filter(ModelRegistry.model_key == "traffic_volume_prediction", ModelRegistry.is_active.is_(True))
                    .order_by(ModelRegistry.trained_at.desc())
                    .first()
                )
                cong_rec = (
                    db.query(ModelRegistry)
                    .filter(ModelRegistry.model_key == "congestion_prediction", ModelRegistry.is_active.is_(True))
                    .order_by(ModelRegistry.trained_at.desc())
                    .first()
                )
                sev_rec = (
                    db.query(ModelRegistry)
                    .filter(ModelRegistry.model_key == "accident_severity_classification", ModelRegistry.is_active.is_(True))
                    .order_by(ModelRegistry.trained_at.desc())
                    .first()
                )
                pred_volume, res_std, vol_conf, cong_label, cong_conf, sev_label, sev_conf = _run_inference(
                    vol_rec, cong_rec, sev_rec
                )

    db.add(
        PredictionResult(
            model_id=vol_rec.id,
            task_name="Traffic Volume & Congestion Forecast",
            area_name=area_name,
            road_name=road_name,
            target_date=target_date_str,
            predicted_value=f"{pred_volume} vehicles | {cong_label}",
            confidence_score=cong_conf or vol_conf,
            details_json={
                "predicted_volume": pred_volume,
                "volume_interval_95": [max(0, int(pred_volume - 1.96 * res_std)), int(pred_volume + 1.96 * res_std)],
                "predicted_congestion_category": cong_label,
                "congestion_confidence": cong_conf,
                "incident_risk_proxy": sev_label,
                "incident_confidence": sev_conf,
            },
        )
    )
    db.commit()

    return {
        "area_name": area_name,
        "road_name": road_name,
        "target_date": target_date_str,
        "weather_conditions": weather_conditions,
        "roadwork_activity": roadwork_activity,
        "predicted_traffic_volume": pred_volume,
        "volume_confidence_interval_95": [max(0, int(pred_volume - 1.96 * res_std)), int(pred_volume + 1.96 * res_std)],
        "volume_confidence": vol_conf,
        "volume_model": f"{vol_rec.algorithm} ({vol_rec.version})",
        "predicted_congestion_category": cong_label,
        "congestion_confidence": cong_conf,
        "congestion_model": f"{cong_rec.algorithm} ({cong_rec.version})",
        "incident_severity_proxy": sev_label,
        "incident_proxy_confidence": sev_conf,
        "disclaimer": "Predictions represent statistical patterns learned from historical Bengaluru observations, not guaranteed future events or exact accident forecasts.",
    }
