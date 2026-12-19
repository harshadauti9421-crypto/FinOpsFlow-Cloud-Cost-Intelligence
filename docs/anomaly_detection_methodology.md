# FinOpsFlow — Anomaly Detection & Alerting Methodology

## 1. Hybrid Statistical + Machine Learning Architecture (`models/anomaly_detection/detector.py`)

FinOpsFlow pairs multivariate unsupervised ML with transparent statistical baselines:

1. **Machine Learning (Isolation Forest):**
   - `Pipeline(StandardScaler(), IsolationForest(n_estimators=200, contamination=0.13, random_state=42))` trained on contiguous daily features from `mart_anomaly_features`:
     - `total_billed_cost`, `gross_usage_billed_cost`, `credits_and_adjustments_billed_cost`, `rolling_7d_avg_billed_cost`, `pct_change_vs_prev_day`, `distinct_resources`, `distinct_services`.
   - Serialized to `models/saved_models/isolation_forest_{slug}.joblib` and predictions persisted to `data/analytics/anomaly_results_{slug}.parquet`.
2. **Statistical Baselines:**
   - **7-Day Rolling Average** (causal prior window `ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING`)
   - **Day-over-Day Percentage Change**
   - **1.5× Interquartile Range (IQR) Bounds**
   - **Z-Score** (`|z| >= 2.0`)
3. **Granular Spike Detectors:**
   - **Service-Level Spikes (`detect_service_level_anomalies`):** Z-score over per-service daily spend (`focus_sample_100k` and `azure_ea_demo`).
   - **Resource-Level Spikes (`detect_resource_level_anomalies`):** Z-score over top attributed resources (`has_resource_id = TRUE`).
   - **Provider-Level Shifts (`detect_provider_level_anomalies`):** Z-score over daily provider spend.

## 2. Output Schema & Epistemic Discipline

Every anomaly record reports: `charge_date`, `provider`, `service`, `resource`, `actual_expenditure`, `expected_baseline`, `pct_cost_change`, `anomaly_score`, `detection_method`, and `suggested_investigation`. Anomalies are strictly presented as **signals requiring investigation**, never as proof of fraud, waste, or billing errors.

## 3. Optional Webhook Alerting (`reporting/alerts.py`)

- Reads `FINOPSFLOW_WEBHOOK_URL` from environment variables (never hardcoded).
- Supports `test_mode=True` dry-run validation, SHA-256 event-key deduplication, graceful HTTP failure handling, and persistent JSONL logging in `logs/alert_notifications.jsonl`.
