# FinOpsFlow — System Architecture Guide

## 1. Architectural Overview

FinOpsFlow implements a 6-layer local analytical data platform built on **Python 3.12**, **Pandas**, **PyArrow**, **Snappy Parquet**, **DuckDB**, **dbt Core**, **scikit-learn**, **Plotly**, **Streamlit**, and **FastAPI**. Its design enforces strict separation of unrelated billing organizations (`dataset_scope`), read-only preservation of raw source files, preservation of negative financial credits/adjustments, and 100% reconciliation across every aggregation layer.

```mermaid
flowchart TB
    subgraph Sources["1. Data Sources (Read-Only)"]
        S1["FOCUS 1.0 Sample (100K & 1M Slice)"]
        S2["Microsoft FinOps Toolkit EA Demo + Refs"]
        S3["Demo Raw AWS CUR Fixture (8 rows)"]
        S4["Demo Telemetry & Deployment Events"]
    end

    subgraph Ingestion["2. Ingestion, Cleaning & Validation"]
        I1["dataset_downloader.py & base_ingestor.py"]
        I2["cleaner.py -> Snappy Parquet"]
        I3["file_validator.py & quality_profiler.py"]
        I4["Provider Separation: aws/ & azure/"]
    end

    subgraph Focus["3. FOCUS 1.0 Standardization"]
        F1["focus_schema.py (Schema & Domain Rules)"]
        F2["normalizer.py (Azure EA & AWS CUR Maps)"]
        F3["Normalized Parquet (data/normalized/)"]
    end

    subgraph Warehouse["4. DuckDB + dbt Core Warehouse"]
        D1["Staging Views (stg_focus_*, stg_cloud_billing)"]
        D2["Intermediate Tables (int_unified_cloud_cost, int_daily_cost_summary)"]
        D3["Core Facts & Dims (fact_cloud_cost, dim_*)"]
        D4["Analytical Marts (mart_*, cost_allocation, unit_economics)"]
    end

    subgraph Intelligence["5. Analytics, ML & Alerting"]
        A1["Unit Economics Engine (unit_economics/engine.py)"]
        A2["Anomaly Detection (detector.py: Isolation Forest + Z-Score/IQR)"]
        A3["Forecasting (forecaster.py) & Recommendations (recommendations/engine.py)"]
        A4["Deployment Impact (deployment_impact.py) & Alerts (reporting/alerts.py)"]
    end

    subgraph Presentation["6. Presentation & APIs"]
        P1["8-Page Streamlit + Plotly Dashboard (dashboard/app.py)"]
        P2["CSV & Excel Exporter (reporting/exporter.py)"]
        P3["FastAPI REST API (backend/main.py) & React Bundle"]
    end

    Sources --> Ingestion --> Focus --> Warehouse --> Intelligence --> Presentation
```

## 2. End-to-End Stage Inputs, Processing & Outputs

| Stage | Primary Modules | Inputs | Outputs |
|---|---|---|---|
| **1. Discovery & Ingestion** | `data_engineering/ingestion/dataset_downloader.py`, `base_ingestor.py`, `ingest_datasets.py` | Remote GitHub/Microsoft CSV & `.csv.gz` | Immutable raw files in `data/raw/`, `download_manifest.json`, SHA-256 ledger `logs/ingestion_ledger.jsonl` |
| **2. Cleaning & Profiling** | `data_engineering/cleaning/cleaner.py`, `file_validator.py`, `quality_profiler.py`, `run_phase2.py` | Raw DataFrames | `data/processed/cleaned_focus_sample_100k.parquet`, `data/processed/aws/`, `data/processed/azure/`, `provider_filter_audit.json`, `phase2_quality_bundle.json` |
| **3. FOCUS 1.0 Standardization** | `data_engineering/focus_normalization/focus_schema.py`, `mapping_config.py`, `normalizer.py`, `run_phase3.py` | Raw FOCUS, Azure EA Actual+Amortized+Refs, AWS CUR fixture | `data/normalized/*.parquet`, `schema_validation_*.json`, `mapping_report_*.json`, `normalization_audit.json` |
| **4. OLAP Warehouse & dbt** | `analytics/dbt/models/**/*.sql`, `analytics/duckdb/run_phase4.py`, `queries.py` | Normalized Parquet + Reference CSVs + Telemetry CSVs | `analytics/duckdb/finopsflow.duckdb` (29 base tables, 8 views), `phase4_sql_benchmark.json` |
| **5. Unit Economics & Impact** | `unit_economics/engine.py`, `analytics/deployment_impact.py` | DuckDB marts (`unit_economics`, `cost_allocation`, `fact_cloud_cost`) | `phase5_unit_economics.json`, 100%-reconciled allocation summaries, pre/post deployment reports |
| **6. ML, Recommendations & Alerts** | `models/anomaly_detection/detector.py`, `forecaster.py`, `recommendations/engine.py`, `reporting/alerts.py` | `mart_anomaly_features`, `mart_cost_forecasting`, `mart_cloud_spend` | `.joblib` models, `data/analytics/anomaly_results_*.parquet`, `phase6_ml_and_recommendations.json`, `logs/alert_notifications.jsonl` |
| **7. Dashboard, Exports & API** | `dashboard/app.py`, `dashboard/pages_impl/*.py`, `dashboard/components/charts.py`, `reporting/exporter.py`, `backend/` | DuckDB marts + JSON reports + ML outputs | 8-page Streamlit UI, Sankey & Waterfall Plotly charts, CSV/XLSX downloads, FastAPI `/api/*` |

## 3. Core Architectural Invariants

1. **Organization Scope Partitioning (`dataset_scope`):** `focus_sandbox_multi_cloud_anonymized` and `microsoft_ea_demo_account` represent independent organizations and billing periods (Sept 2024 vs June 2024) and are never summed together, enforced by `assert_no_cross_scope_contamination.sql`.
2. **Financial Sign & Basis Preservation:** Credits (`Credit`), refunds/adjustments (`Adjustment`), and negative usage re-ratings (`BilledCost < 0`) are preserved across every pipeline stage. `BilledCost` (invoiced cash basis) and `EffectiveCost` (amortized commitment basis) are never conflated.
3. **1:1 Grain Unit Economics Joins:** Telemetry rows (`Environment x Region x UserType`) are pre-aggregated to `(dataset_scope, activity_date)` before joining `daily_cloud_cost`, verified by `assert_unit_economics_no_multiplication.sql`.
4. **Read-Only DuckDB Connections:** Dashboard, API, ML, and reporting layers open `finopsflow.duckdb` with `read_only=True`, preventing accidental mutation during analytics.
