# FinOpsFlow — Technical Architecture

## 1. Layered Data Architecture

```text
[Official Public Sources]
   │  ├─ FinOps Foundation FOCUS-Sample-Data (100K & 1M genuine slices)
   │  ├─ Microsoft FinOps Toolkit EA Demo (Actual + Amortized + Reference CSVs)
   │  └─ Clearly Labelled Demo Telemetry & Deployment Events (data/telemetry/)
   ▼
[Ingestion & Cleaning] (data_engineering/ingestion/, data_engineering/cleaning/)
   │  ├─ Read-only CSV / CSV.GZ / Parquet ingestion + SHA-256 ledger
   │  └─ Missing analysis, date/numeric/currency checks, negative-credit preservation
   ▼
[FOCUS 1.0 Standardization] (data_engineering/focus_normalization/)
   │  ├─ Native Azure EA Actual + Amortized + Reference lookups -> FOCUS 1.0 Parquet
   │  ├─ AWS CUR 1.0/2.0 -> FOCUS 1.0 mapper (strict BilledCost vs EffectiveCost separation)
   │  └─ Schema & domain conformance validation + flagged-row audit reports
   ▼
[DuckDB + dbt Core Warehouse] (analytics/dbt/, analytics/duckdb/)
   │  ├─ Staging: stg_focus_billing, stg_cloud_billing, stg_aws_billing, stg_azure_billing,
   │  │           stg_user_telemetry, stg_deployment_events
   │  ├─ Core Analytics: fact_cloud_cost, fact_user_telemetry, dim_cloud_provider, dim_date, dim_resource
   │  └─ Marts: daily_cloud_cost, monthly_cloud_cost, service_cost_analysis,
   │            cost_allocation, unit_economics, mart_cloud_spend, mart_resource_spend,
   │            mart_unit_economics, mart_anomaly_features, mart_cost_forecasting
   ▼
[Analytics, ML & Reporting]
   │  ├─ Unit Economics Engine (billing-only + demo-telemetry Cost per Premium User)
   │  ├─ Isolation Forest Anomaly Detection + Service-Level Z-Score Spikes
   │  ├─ Deployment Impact Analysis (before/after observed association)
   │  └─ CSV & Excel (.xlsx) Exporter (reporting/exporter.py)
   ▼
[Interactive Streamlit Dashboard] (dashboard/app.py)
      └─ 7 Pages with Navy/Blue/Teal enterprise theme (Light & Dark modes) & FX conversion
```

## 2. Key Financial & Engineering Safeguards

1. **Strict Scope Isolation**: `focus_sandbox_multi_cloud_anonymized` and `microsoft_ea_demo_account` belong to unrelated organizations and periods; every SQL mart and query partitions by `dataset_scope`.
2. **Negative Cost Preservation**: Credits, refunds, and usage re-rating adjustments (`BilledCost < 0`) are preserved across cleaning, FOCUS normalization, and DuckDB marts so invoice totals reconcile.
3. **BilledCost vs EffectiveCost Integrity**: Native Azure EA `Actual` (`BilledCost`) and `Amortized` (`EffectiveCost`) are joined at `(Date, SubscriptionId, ResourceId, MeterId, Quantity, PricingModel, ReservationId, benefitId, _row_seq)`. AWS CUR `UnblendedCost` is never blindly copied to `EffectiveCost` on commitment-covered rows without amortization fields.
4. **Zero Many-to-Many Multiplication**: `unit_economics` aggregates daily costs and daily telemetry to `(dataset_scope, charge_date)` 1:1 grain before joining, verified by dbt singular test `assert_unit_economics_no_multiplication.sql`.
5. **100% Allocation Reconciliation**: `cost_allocation` and `compute_telemetry_unit_economics` verify that allocated sub-pools sum back to the original cost pool (`reconciliation_diff < 0.01`).
