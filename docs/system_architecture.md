# FinOpsFlow — System Architecture

## 1. End-to-End Layered Data Architecture

```text
+------------------------------------------------------------------------------+
| 1. SOURCES (Preserved Read-Only under data/raw/, data/reference/, telemetry) |
|   - FinOps Foundation FOCUS 1.0 Sample (focus_sample_100000.csv.gz, 100K)    |
|   - FOCUS 1.0 Full Table Scalability Slice (focus_sample_1m_real.csv.gz, 1M) |
|   - Microsoft FinOps Toolkit v15 EA Demo (Actual, Amortized, FOCUS, Refs)    |
|   - Demo Raw AWS CUR Fixture (demo_aws_cur_fixture.csv - 8 rows)             |
|   - Clearly Labelled Demo Telemetry & Deployments (data/telemetry/)          |
+------------------------------------------------------------------------------+
                                       |
                                       v
+------------------------------------------------------------------------------+
| 2. INGESTION & CLEANING (data_engineering/ingestion/, cleaning/, validation/)|
|   - SHA-256 duplicate-ingestion ledger (logs/ingestion_ledger.jsonl)         |
|   - Date/numeric/ISO currency/ResourceId checks + IQR line-item outlier flag |
|   - Negative credits/refunds/adjustments preserved; rejected rows logged     |
|   - Snappy Parquet outputs: data/processed/aws/ and data/processed/azure/    |
|   - MVP provider filter audit: 100,000 -> 99,315 AWS+Azure (685 excluded)    |
+------------------------------------------------------------------------------+
                                       |
                                       v
+------------------------------------------------------------------------------+
| 3. FOCUS 1.0 STANDARDIZATION (data_engineering/focus_normalization/)         |
|   - Schema & domain conformance validator (focus_schema.py)                  |
|   - Azure EA Actual + Amortized + Reference -> FOCUS 1.0 Parquet ($0 diff)   |
|   - AWS CUR 1.0/2.0 -> FOCUS 1.0 mapper (BilledCost != EffectiveCost)        |
+------------------------------------------------------------------------------+
                                       |
                                       v
+------------------------------------------------------------------------------+
| 4. DUCKDB + DBT CORE OLAP WAREHOUSE (analytics/dbt/, analytics/duckdb/)      |
|   - Staging: stg_focus_billing, stg_focus_aws, stg_focus_azure,              |
|              stg_cloud_billing, stg_user_telemetry, stg_deployment_events    |
|   - Intermediate: int_unified_cloud_cost, int_cloud_cost, int_resource_cost, |
|                   int_daily_cost_summary, int_daily_usage                    |
|   - Marts: fact_cloud_cost, dim_*, mart_daily_cloud_cost,                    |
|            mart_monthly_cloud_cost, mart_provider_cost, mart_service_cost,   |
|            mart_resource_cost, cost_allocation, unit_economics,              |
|            mart_anomaly_features, mart_anomaly_results, mart_cost_forecasting|
+------------------------------------------------------------------------------+
                                       |
                                       v
+------------------------------------------------------------------------------+
| 5. ANALYTICS, ML, ALERTS & EXPORTS                                           |
|   - Unit Economics (Billing-Only + Demo Telemetry with 100% reconciliation)  |
|   - Isolation Forest + Statistical Z-Score/IQR (Daily/Service/Resource/Prov) |
|   - Deployment Impact Analysis + Simulated +40% Cost/Customer Demo Scenario  |
|   - Optional Webhook Alerting (reporting/alerts.py) with deduplication       |
|   - CSV & Excel (.xlsx) Export Engine (reporting/exporter.py)                |
+------------------------------------------------------------------------------+
                                       |
                                       v
+------------------------------------------------------------------------------+
| 6. STREAMLIT 8-PAGE ENTERPRISE DASHBOARD (dashboard/app.py) + FASTAPI        |
|   1. Executive Overview    2. Cloud Cost Analysis   3. Unit Economics        |
|   4. Anomaly Detection     5. Deployment Impact     6. Cost Allocation       |
|   7. FOCUS Data Quality    8. Data Management                                |
+------------------------------------------------------------------------------+
```

## 2. Core Architectural Principles

1. **Strict Scope Isolation (`dataset_scope`)**: Unrelated organizations (`focus_sandbox_multi_cloud_anonymized` and `microsoft_ea_demo_account`) are never merged into one company total.
2. **Financial Integrity**: Negative credits, refunds, and usage adjustments are preserved end-to-end across cleaning, FOCUS normalization, and dbt marts.
3. **Currency Separation**: Native billing amounts remain in `USD`; display conversions (`INR`, `EUR`, `GBP`, `JPY`) use `data/reference/currency_rates.csv` strictly at presentation time.
4. **Zero Join Multiplication**: `unit_economics` aggregates daily billing and daily telemetry to 1:1 `(dataset_scope, charge_date)` grain prior to joining, enforced by dbt singular test `assert_unit_economics_no_multiplication.sql`.
5. **100% Allocation Reconciliation**: `cost_allocation` and `compute_telemetry_unit_economics` verify allocated pools sum back to source expenditure (`diff < 0.01`).
