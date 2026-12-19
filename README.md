# FinOpsFlow — Cloud Cost Intelligence & Unit Economics Engine

An end-to-end FinOps Data Engineering, FOCUS 1.0 Standardization, DuckDB/dbt Analytics, Unit Economics, Anomaly Detection, Deployment Impact, Cost Allocation (Sankey & Waterfall), Webhook Alerting, and Interactive 8-Page Streamlit Dashboard platform.

---

## 1. Problem Statement & Objectives

Enterprises running workloads across AWS and Microsoft Azure struggle to translate raw multi-cloud billing exports into business unit economics. FinOpsFlow transforms standardized FOCUS 1.0 billing data into actionable financial intelligence:

- **Total, Daily, Weekly & Monthly Cloud Spend** across providers, services, resources, regions, and charge categories.
- **Financial Data Integrity**: Preserves negative credits, refunds, and adjustments (`BilledCost < 0`), keeps `BilledCost` separate from `EffectiveCost`, and avoids mixing currencies without documented FX rates.
- **Unit Economics**: Calculates Cost per Premium User, Cost per Active User, Cost per API Call, Cost per Attributed Resource, and Cost per GB-Month with 100% cost-pool reconciliation.
- **Anomaly Detection & Deployment Impact**: Combines Isolation Forest ML + statistical baselines (7-day rolling mean, IQR, Z-score) at daily, service, resource, and provider granularity, plus before/after deployment comparison and optional webhook alerts.

---

## 2. Technology Stack

| Layer | Technology |
|---|---|
| Language | Python 3.12 |
| Processing & Storage | Pandas, NumPy, Apache Arrow / PyArrow, Snappy Parquet |
| Analytical OLAP & Modeling | DuckDB, dbt Core (`dbt-duckdb`), SQL |
| Machine Learning & Stats | scikit-learn (Isolation Forest, Linear Regression), SciPy |
| Visualization & Dashboard | Streamlit, Plotly (Sankey, Waterfall, Time-Series, Breakdown) |
| Reporting & Alerting | OpenPyXL (`.xlsx`), CSV, `httpx` Webhooks (`FINOPSFLOW_WEBHOOK_URL`) |
| Testing | Pytest (44 automated tests) + dbt Schema & Financial Reconciliation Tests |

---

## 3. Data Sources, Authenticity & Limitations

- **Primary Billing Dataset:** FinOps Foundation [FOCUS Sample Data v1.0](https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data/tree/main/FOCUS-1.0) (`focus_sample_100000.csv.gz`, **100,000 rows**: 94,351 AWS, 4,964 Microsoft Azure, 683 Oracle, 2 Google Cloud; **99,315 AWS + Azure MVP rows** after filtering). Preserved unmodified in `data/raw/focus/`.
- **Scalability Slice:** `focus_sample_1m_real.csv.gz` (1,000,000 genuine AWS rows streamed from `focus_data_table.csv.gz`, no synthetic row duplication).
- **Provider Reference & Demo Exports:** Microsoft FinOps Toolkit v15 EA Demo (`EA-Cost-Actual.csv`, `EA-Cost-Amortized.csv`, `EA-Cost-FOCUS_1.0.csv`, and official reference tables) preserved under `data/raw/microsoft_toolkit/`.
- **Raw AWS CUR Demonstration Fixture:** Clearly labelled 8-row `data/raw/aws/demo_aws_cur_fixture.csv` demonstrating raw AWS CUR -> FOCUS 1.0 mapping without mixing into primary analytics totals.
- **Demonstration Telemetry:** `data/telemetry/demo_user_activity_telemetry.csv` and `demo_deployment_events.csv` (`is_demonstration_data = True`) because public billing exports do not contain internal user activity or deployment dates.

---

## 4. Key Modules & Project Structure

```text
FinOpsFlow/
├── data/
│   ├── raw/                  # Immutable raw datasets (focus/, microsoft_toolkit/, aws/, azure/)
│   ├── processed/            # Cleaned Snappy Parquet separated into aws/ and azure/
│   ├── normalized/           # FOCUS 1.0 standardized Parquet datasets
│   ├── reference/            # Official reference lookups + static currency_rates.csv
│   ├── telemetry/            # Clearly labelled demonstration user & deployment CSVs
│   ├── analytics/            # Consolidated anomaly & ML Parquet/JSON outputs
│   └── reports/              # Validation, quality, normalization, SQL & benchmark JSON/MD
├── data_engineering/         # Ingestion, cleaning, quality profiling, FOCUS 1.0 normalization
├── analytics/
│   ├── dbt/                  # dbt Core staging, intermediate, fact/dim & mart models + tests
│   ├── duckdb/               # Parameterized analytical SQL queries & phase runner
│   └── deployment_impact.py  # Pre/post deployment comparison + 40% demo scenario
├── unit_economics/           # Billing-only & demo-telemetry unit economics + reconciliation
├── models/                   # Isolation Forest, resource/service/provider spike detectors & forecasting
├── recommendations/          # Rule-based FinOps optimization recommendations
├── reporting/                # CSV/Excel exporter (exporter.py) + optional webhook alerts (alerts.py)
├── dashboard/                # 8-page Streamlit + Plotly enterprise dashboard (app.py, components/)
├── backend/ & frontend/      # Optional FastAPI REST API + React production bundle
├── docs/                     # Complete technical, validation, methodology & performance docs
├── logs/                     # SHA-256 ingestion ledger & webhook alert notification log
├── scripts/                  # run_pipeline.py & run_performance_benchmark.py
└── tests/                    # Automated Pytest suites
```

---

## 5. Setup & Execution Instructions

### Install Dependencies
```powershell
cd C:\Users\DELL\Desktop\FinOpsFlow
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Run End-to-End Pipeline
```powershell
.\.venv\Scripts\python.exe -m scripts.run_pipeline
```

### Launch the 8-Page Streamlit Dashboard
```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```
Pages: **Executive Overview**, **Cloud Cost Analysis**, **Unit Economics**, **Anomaly Detection**, **Deployment Impact**, **Cost Allocation (Sankey & Waterfall)**, **FOCUS Data Quality**, and **Data Management**.

### Run Automated Tests & Benchmarks
```powershell
.\.venv\Scripts\python.exe -m pytest tests -v
.\.venv\Scripts\python.exe -m scripts.run_performance_benchmark
```

---

## 6. Performance Results (Measured)

| Scale | Rows | Ingestion (s) | Cleaning + Parquet (s) | DuckDB Query (s) | Total (s) | Peak Memory (MB) | Parquet Size (MB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 100K | 100,000 | 3.7748 | 3.0219 | 0.0456 | 6.8423 | 135.92 | 6.13 |
| 500K | 500,000 | 14.7628 | 15.1983 | 0.1437 | 30.1048 | 635.68 | 32.10 |
| 1M | 1,000,000 | 24.4202 | 21.6567 | 0.0741 | 46.1510 | 1,264.61 | 66.25 |

DuckDB mart queries across both scopes execute in **57–143 ms**.

---

## 7. Documentation Index

- [System Architecture](docs/system_architecture.md)
- [Data Sources & Provenance](docs/data_sources.md)
- [Dataset Inspection Report](docs/dataset_inspection_report.md)
- [Data Dictionary](docs/data_dictionary.md)
- [Data Quality Report](docs/data_quality_report.md)
- [FOCUS 1.0 Validation Report](docs/focus_validation_report.md)
- [Normalization Audit Report](docs/normalization_audit.md)
- [Analytics Methodology](docs/analytics_methodology.md)
- [Unit Economics Methodology](docs/unit_economics_methodology.md)
- [Anomaly Detection & Alerting Methodology](docs/anomaly_detection_methodology.md)
- [Performance Report](docs/performance_report.md)

---

## 8. Future Scope

- Live AWS S3 CUR 2.0 and Azure Cost Management scheduled exports with OIDC/IAM authentication.
- Integration with real product telemetry (API Gateway / Auth / Kubernetes metrics) to replace demonstration telemetry.
- Automated multi-currency ECB/FX API rate ingestion for non-USD billing accounts.
