# Machine Learning Methodology – TrafficIQ

## Strict Anti-Leakage & Evaluation Rules
- **Chronological Splitting**: All supervised models sort observations by `observed_date` ascending and split strictly by date cutoff (`80%` earliest dates for training, `20%` latest dates for evaluation). Random shuffling is never used on time-indexed traffic data.
- **Causal Lag Features**: Rolling 7-day averages (`roll7_volume`, `roll7_congestion`, `roll7_speed`) and `lag1_volume` are computed per `(area_name, road_name)` using `.shift(1)` so future targets never leak into past feature rows.
- **Class Imbalance Handling**: Supervised classifiers apply `class_weight="balanced"` where supported and report weighted Precision, Recall, F1-score, Confusion Matrix, and ROC-AUC.
- **Artifact Persistence**: Every model pipeline (preprocessing `ColumnTransformer` + estimator) is serialized via `joblib` under `data/models/` and tracked in `model_registry` and `model_metrics`.

## Four Implemented Model Families
1. **Model 1 – Traffic Volume Prediction (Regression)**:
   - Algorithms: `LinearRegression`, `RandomForestRegressor`, `GradientBoostingRegressor`
   - Metrics: `MAE`, `RMSE`, `R2` (plus 95% residual prediction interval)
2. **Model 2 – Congestion Category Prediction (Multi-class Classification)**:
   - Algorithms: `RandomForestClassifier`, `GradientBoostingClassifier`, `XGBClassifier`
   - Metrics: `Accuracy`, `Precision`, `Recall`, `F1_Score`, `Confusion Matrix`
3. **Model 3 – Accident / Incident Severity Classification**:
   - Uses uploaded OpenCity/BTP `AccidentRecord.severity` labels when >= 40 multi-class rows exist; otherwise trains an explicitly labeled **High-Incident Risk Proxy (`incident_reports >= 2`)** using `LogisticRegression`, `RandomForestClassifier`, and `GradientBoostingClassifier`, evaluated with `Precision`, `Recall`, `F1_Score`, `ROC_AUC`, and `Confusion Matrix`. Does not claim to predict exact future accidents.
4. **Model 4 – Traffic Pattern Clustering (Unsupervised)**:
   - Algorithms: `KMeans (k=4)` and `DBSCAN` over standardized volume, speed, congestion, capacity utilization, TTI, and Bengaluru coordinates (`lat`, `lon`).
   - Metrics: `Silhouette_Score` and per-cluster feature centroids.
