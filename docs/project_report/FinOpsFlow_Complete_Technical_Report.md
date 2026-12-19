# FinOpsFlow — Cloud Cost Intelligence & Unit Economics Engine
## Complete Technical Audit, Architecture & Implementation Report

**Project Name:** FinOpsFlow  
**Project Title:** Cloud Cost Intelligence & Unit Economics Engine  
**Domain:** FinOps (Cloud Financial Operations), Cloud Cost Analytics, Data Engineering & Business Intelligence  
**Repository Path:** `FinOpsFlow/`  
**Audit & Report Date:** December 2026  

---

## Table of Contents

- [Chapter 1: Executive Summary](#chapter-1-executive-summary)
- [Chapter 2: Problem Statement and Requirements](#chapter-2-problem-statement-and-requirements)
- [Chapter 3: Domain Understanding](#chapter-3-domain-understanding)
- [Chapter 4: Dataset and Data Source Analysis](#chapter-4-dataset-and-data-source-analysis)
- [Chapter 5: System Architecture](#chapter-5-system-architecture)
- [Chapter 6: Technology Stack](#chapter-6-technology-stack)
- [Chapter 7: Data Engineering Pipeline](#chapter-7-data-engineering-pipeline)
- [Chapter 8: FOCUS Standardization Engine](#chapter-8-focus-standardization-engine)
- [Chapter 9: Database and Analytical Modeling](#chapter-9-database-and-analytical-modeling)
- [Chapter 10: Unit Economics](#chapter-10-unit-economics)
- [Chapter 11: Statistical Analysis and Machine Learning](#chapter-11-statistical-analysis-and-machine-learning)
- [Chapter 12: Deployment Impact Analysis](#chapter-12-deployment-impact-analysis)
- [Chapter 13: Cost Allocation and Recommendations](#chapter-13-cost-allocation-and-recommendations)
- [Chapter 14: Dashboard Documentation](#chapter-14-dashboard-documentation)
- [Chapter 15: Testing and Validation](#chapter-15-testing-and-validation)
- [Chapter 16: Performance and Scalability](#chapter-16-performance-and-scalability)
- [Chapter 17: Security and Configuration](#chapter-17-security-and-configuration)
- [Chapter 18: Limitations and Future Scope](#chapter-18-limitations-and-future-scope)
- [Chapter 19: Conclusion](#chapter-19-conclusion)
- [Chapter 20: Technical Appendix](#chapter-20-technical-appendix)

---

## Chapter 1: Executive Summary

### 1.1 Project Introduction
**FinOpsFlow** is an end-to-end Cloud Financial Operations (FinOps), data engineering, and unit economics analytics platform built in Python. It ingests standardized and native multi-cloud billing exports, validates financial and schema integrity, normalizes raw provider schemas to the **FinOps Open Cost and Usage Specification (FOCUS 1.0)**, models analytical marts in **DuckDB** via **dbt Core**, evaluates unit economics and pre/post-deployment cost shifts, detects spending anomalies using **Isolation Forest** and statistical baselines, and presents reconciled insights through an **8-page Streamlit + Plotly** dashboard and optional **FastAPI** REST backend.

### 1.2 Project Objectives
1. **Standardize Multi-Cloud Billing:** Validate already-FOCUS datasets and map provider-specific exports (Microsoft Azure EA Actual/Amortized and AWS CUR 1.0/2.0) into a unified FOCUS 1.0 schema without losing financial lineage.
2. **Preserve Financial Accuracy:** Keep negative credits, refunds, and usage re-rating adjustments intact, preserve `BilledCost` separately from amortized `EffectiveCost`, and prevent currency mixing.
3. **Connect Spend to Business Activity:** Compute Unit Economics (`Cost per Premium User`, `Cost per Active User`, `Cost per API Call`, `Cost per Attributed Resource`, `Cost per GB-Month`, `Cost per vCPU-Hour`) with 100% cost-pool reconciliation and zero join multiplication.
4. **Deliver Actionable Intelligence:** Combine unsupervised ML (Isolation Forest) with rolling averages, IQR, and Z-score anomaly detection, deployment impact comparison, Sankey/Waterfall visual analytics, and optional webhook alerts.

### 1.3 Business Problem & Proposed Solution
Traditional cloud billing portals show aggregate invoice totals by service or account, leaving engineering and finance teams unable to answer unit-level efficiency questions (e.g., *How much infrastructure spend supports one Premium User or 1,000 API calls?*, *Why did net billed cost drop below zero on credit days?*, or *Did a release coincide with a 40% jump in cost per customer?*). FinOpsFlow solves this with an auditable, local-first analytical pipeline that reconciles every dollar from raw CSV/GZIP ingestion through DuckDB/dbt marts to interactive executive visuals.

### 1.4 Major Features & Verified Outcomes
- **Automated Data Pipeline (`scripts/run_pipeline.py`):** Runs end-to-end in **98.77s**, generating Snappy Parquet files, 37 dbt models in `analytics/duckdb/finopsflow.duckdb` (`189,018,112` bytes), unit economics, ML models, and JSON/Markdown audit reports.
- **Data Scale & Filtering:** Processes **100,000** FinOps Foundation FOCUS 1.0 rows (`$1,426.9224` Net `BilledCost`, `$914.6000` `EffectiveCost`), separates **99,315** AWS+Azure MVP rows (`94,351` AWS + `4,964` Microsoft Azure) into `data/processed/aws/` and `data/processed/azure/`, processes **135,272** Microsoft EA Demo rows (`$35,445.8590` `BilledCost`, `$0.0000` reconciliation diff vs Microsoft's official FOCUS export), and benchmarks up to **1,000,000** genuine FOCUS rows (`0.0741s` DuckDB query latency).
- **Automated Verification:** **76/76** dbt schema and financial reconciliation tests pass (`3.10s`) and **44/44** Pytest unit/integration/UI tests pass (`106.17s`).

---

## Chapter 2: Problem Statement and Requirements

### 2.1 Detailed Problem Statement
Enterprises operating workloads across Amazon Web Services (AWS) and Microsoft Azure receive millions of granular billing line items with incompatible schemas, pricing models (On-Demand, Reserved Instances, Savings Plans), negative adjustment entries, and missing resource tags. Without a standardized analytical warehouse and unit-level cost attribution layer, organizations experience:
- **Cross-Cloud Schema Fragmentation:** AWS CUR (`lineItem/UnblendedCost`, `reservation/EffectiveCost`) and Azure EA (`Actual` vs `Amortized` files, `CostInBillingCurrency`) use different column names, granularity, and amortization semantics.
- **Silent Financial Distortion:** Naive ETL scripts drop negative rows, mix currencies, or perform many-to-many joins against user telemetry, inflating reported cloud expenditure.
- **Lack of Business Context:** Raw cloud invoices lack application metrics (Active Users, Premium Subscribers, API Calls) and deployment markers.

### 2.2 Functional Requirements (Verified Against Codebase)
- **FR1 — Safe Ingestion & Provenance:** Read `.csv`, `.csv.gz`, and `.parquet` read-only with SHA-256 duplicate-ingestion tracking (`data_engineering/ingestion/base_ingestor.py`).
- **FR2 — Cleaning & Validation:** Profile missing values, duplicates, invalid dates, non-numeric values, ISO currency codes, and `ResourceId` coverage while preserving negative credits (`data_engineering/cleaning/cleaner.py`).
- **FR3 — FOCUS 1.0 Standardization:** Validate FOCUS 1.0 conformance (`focus_schema.py`) and map native Azure EA & AWS CUR schemas (`normalizer.py`).
- **FR4 — OLAP Warehouse:** Load Parquet/CSV into DuckDB via modular dbt Core staging, intermediate, fact, dimension, and mart models (`analytics/dbt/`).
- **FR5 — Multi-Dimensional Cost & Unit Economics Analytics:** Support daily, weekly, monthly, provider, service, resource, region, charge-category, and unit-economics metrics (`analytics/duckdb/queries.py`, `unit_economics/engine.py`).
- **FR6 — Anomaly Detection, Deployment Impact & Alerts:** Detect daily/service/resource/provider anomalies (`models/anomaly_detection/detector.py`), compare pre/post deployment windows (`analytics/deployment_impact.py`), and support optional deduplicated webhooks (`reporting/alerts.py`).
- **FR7 — Interactive Dashboard & Exports:** Provide an 8-page Streamlit + Plotly UI (`dashboard/app.py`) with sidebar filters, Sankey & Waterfall charts, and CSV/Excel (`.xlsx`) downloads (`reporting/exporter.py`).

### 2.3 Non-Functional Requirements
- **Accuracy & Auditability:** Every aggregated metric must reconcile to source totals (`diff < $0.01`); rejected/flagged rows are logged, never silently dropped.
- **Scope Isolation:** Unrelated organizations (`focus_sandbox_multi_cloud_anonymized` and `microsoft_ea_demo_account`) must never be combined into one total (`assert_no_cross_scope_contamination.sql`).
- **Performance:** Sub-second interactive DuckDB query latency (`57–143 ms` measured across analytical marts).
- **Honesty & Transparency:** Clearly label demonstration telemetry, demonstration fixtures, and simulated scenarios; mark unavailable real-world metrics explicitly rather than fabricating values.

---

## Chapter 3: Domain Understanding

### 3.1 Introduction to FinOps & Cloud Financial Management
**FinOps** (Cloud Financial Operations) is an operational framework and cultural practice that brings financial accountability to the variable spend model of cloud computing. Unlike traditional capital-expenditure IT procurement, cloud infrastructure scales elastically per second/hour/GB, requiring cross-functional collaboration among Engineering, Finance, and Product teams across three iterative phases: **Inform** (visibility & allocation), **Optimize** (rates & usage efficiency), and **Operate** (continuous governance & unit economics).

### 3.2 Multi-Cloud Cost Management & FOCUS 1.0
In a multi-cloud environment, AWS and Microsoft Azure report costs using different conventions:
- **Invoiced (`BilledCost`) vs. Amortized (`EffectiveCost`):** If an organization buys a 1-year Reserved Instance upfront, `BilledCost` spikes on the purchase date while daily usage rows show `$0.00`. `EffectiveCost` spreads that upfront commitment evenly across the usage hours so engineering teams see the true daily run-rate.
- **FOCUS 1.0 (FinOps Open Cost and Usage Specification):** An open-source specification maintained by the FinOps Foundation (`https://focus.finops.org/docs/specification/v1-0/`) that standardizes cloud billing columns (e.g., `BilledCost`, `EffectiveCost`, `ListCost`, `ContractedCost`, `ChargeCategory`, `ProviderName`, `ServiceName`, `ChargePeriodStart/End`) so multi-cloud SQL queries and dashboards work uniformly without provider-specific rewrites.

### 3.3 Unit Economics & Cloud Cost Optimization
Total cloud spend rising by 20% is not automatically bad if active users or revenue grew by 50%. **Cloud Unit Economics** normalizes infrastructure spend against business demand (`Cost per Active User`, `Cost per Premium User`, `Cost per API Call`, `Cost per GB-Month`), enabling teams to distinguish healthy scaling from architectural regressions (such as a release that increases cost per customer by 40%).

---

## Chapter 4: Dataset and Data Source Analysis

### 4.1 Complete Dataset Inventory (Observed from `data/` and `data_engineering/ingestion/dataset_registry.py`)

| Dataset Key / File | Source & URL | Format | Rows × Cols | Date Range | Authenticity / Classification |
|---|---|---|---|---|---|
| `focus_sample_100k` (`focus_sample_100000.csv.gz`) | FinOps Foundation FOCUS-Sample-Data (`https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data`) | GZIP CSV (`9,173,495 B`) | `100,000 × 44` | `2024-03-21` to `2024-09-30` (31 distinct days; 30 contiguous Sept days) | **Primary Billing Dataset** (`anonymized_real_world_sample`, CC BY 4.0) |
| `focus_sample_1m_real.csv.gz` | Same repo (`FOCUS-1.0/focus_data_table.csv.gz`, streamed first 1M rows) | GZIP CSV (`87,168,583 B`) | `1,000,000 × 44` | `2024-09-01` to `2024-09-30` | Scalability Benchmark Slice (AWS-only slice, no synthetic duplication) |
| `focus_sample_10000.csv` | Same repo (`FOCUS-1.0/focus_sample_10000.csv`) | CSV (`7,529,214 B`) | `10,000 × 44` | — | Lightweight reference sample in `data/raw/focus/` |
| `azure_ea_actual` (`EA-Cost-Actual.csv`) | Microsoft FinOps Toolkit v15 (`https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data`) | CSV (`141,330,529 B`) | `135,253 × 55` | `2024-06-01` to `2024-06-19` (19d) | Official Provider Raw Demo Export (`ea_demo_account_sample`, MIT) |
| `azure_ea_amortized` (`EA-Cost-Amortized.csv`) | Microsoft FinOps Toolkit v15 | CSV (`141,354,091 B`) | `135,271 × 55` | `2024-06-01` to `2024-06-19` (19d) | Official Provider Raw Demo Export (`ea_demo_account_sample`, MIT) |
| `azure_ea_focus_1_0` (`EA-Cost-FOCUS_1.0.csv`) | Microsoft FinOps Toolkit v15 | CSV (`204,354,862 B`) | `135,272 × 96` | `2024-06-01` to `2024-06-19` (19d) | Official Pre-Standardized FOCUS 1.0 Benchmark Export |
| Microsoft Toolkit Reference CSVs (6 files) | `PricingUnits.csv` (383×4), `Regions.csv` (500×3), `Services.csv` (397×9), `ResourceTypes.csv` (2,013×9), `CommitmentDiscountEligibility.csv` (99,224×3), `InstanceSizeFlexibility.csv` (1,386×3) | CSV | `383` to `99,224` rows | N/A | Official Reference Lookup Tables (`supplementary_reference_data`) |
| `demo_aws_cur_fixture.csv` | Local FinOpsFlow fixture (`data/raw/aws/`) | CSV (`1,400 B` est. / 8 data rows) | `8 × 19` | `2024-09-01` to `2024-09-04` | **Clearly Labelled Demonstration Fixture** (Raw AWS CUR -> FOCUS demo) |
| `currency_rates.csv` | Local static FX reference (`data/reference/`) | CSV (`412 B`) | `5 × 5` | `2024-09-30` | Static Display FX Reference (`USD`, `INR`, `EUR`, `GBP`, `JPY`) |
| `demo_user_activity_telemetry.csv` | `telemetry_generator.py` (`data/telemetry/`) | CSV (`42,598 B`) | `316 × 11` | `2024-06-01` to `2024-09-30` (49d) | **Clearly Labelled Demonstration Telemetry** (`is_demonstration_data=True`) |
| `demo_deployment_events.csv` | `telemetry_generator.py` (`data/telemetry/`) | CSV (`772 B`) | `3 × 9` | `2024-06-10` to `2024-09-22` | **Clearly Labelled Demonstration Deployment Events** |

### 4.2 Provider Representation & MVP Filtering (`data/reports/provider_filter_audit.json`)
In the primary `focus_sample_100k` dataset (`100,000` total records):
- **AWS:** `94,351` rows (`94.35%`) — Net `BilledCost = $833.6123`, `EffectiveCost = $304.3200` (`50` services)
- **Microsoft (Azure):** `4,964` rows (`4.96%`) — Net `BilledCost = $567.2104`, `EffectiveCost = $587.2800` (`33` services)
- **Oracle (Excluded in MVP Filter):** `683` rows (`0.68%`) — Net `BilledCost = $26.0832`, `EffectiveCost = $23.0000` (`12` services)
- **Google Cloud (Excluded in MVP Filter):** `2` rows (`0.002%`) — Net `BilledCost = $0.0165`, `EffectiveCost = $0.0000` (`2` services, dated `2024-03-21`)
- **AWS + Microsoft Azure MVP Subset:** **`99,315` rows** (`685` non-MVP rows excluded when MVP filter is active; separated into `data/processed/aws/aws_focus_cleaned.parquet` and `data/processed/azure/azure_focus_cleaned.parquet`).

### 4.3 Data Quality Profile & Dataset Limitations
- **Full-Row & Primary Key Duplicates:** `0` full-row duplicates in `focus_sample_100k`, `azure_ea_actual`, `azure_ea_amortized`, and `azure_ea_focus_1_0`; `0` `Id` primary-key duplicates in `focus_sample_100k`.
- **Missing Values (`focus_sample_100k`):** `33` of `44` columns contain nulls: `ChargeClass` (100% / 100,000), `CommitmentDiscountName` (99,985), `CommitmentDiscountId/Type/Category/Status` (99,757), `ResourceName` (95,036), `AvailabilityZone` (89,370), `ResourceType` (79,858), `Tags` (31,342), `ResourceId` (8,455 / `8.46%` unattributed), `BillingCurrency` (4 rows `MISSING`).
- **Temporal Limitations:** `focus_sample_100k` spans 31 distinct charge dates (`2024-03-21` plus 30 contiguous days `2024-09-01`..`2024-09-30`, leaving a 163-day calendar gap). `azure_ea_demo` spans 19 contiguous days (`2024-06-01`..`2024-06-19`). Neither supports 30-day forward or seasonal multi-month forecasting.
- **No Production Telemetry:** Public billing exports contain zero user counts, API gateway metrics, CPU/RAM utilization, or deployment logs; user-level unit economics rely on clearly labelled demonstration telemetry.

---

## Chapter 5: System Architecture

### 5.1 Complete End-to-End Architecture Diagram

```mermaid
flowchart LR
    A["Raw Sources<br/>data/raw/focus/<br/>data/raw/microsoft_toolkit/<br/>data/raw/aws/<br/>data/telemetry/"] --> B["Ingestion & Cleaning<br/>base_ingestor.py<br/>cleaner.py<br/>run_phase2.py"]
    B --> C["Processed Parquet<br/>data/processed/aws/<br/>data/processed/azure/<br/>logs/ingestion_ledger.jsonl"]
    B --> D["FOCUS 1.0 Engine<br/>focus_schema.py<br/>normalizer.py<br/>run_phase3.py"]
    D --> E["Normalized Parquet<br/>focus_sample_100k.parquet<br/>azure_ea_focus_1_0.parquet<br/>demo_aws_cur_fixture_focus_1_0.parquet"]
    E --> F["dbt Core + DuckDB<br/>37 Models & 76 Tests<br/>finopsflow.duckdb"]
    F --> G["Analytics & ML<br/>unit_economics/engine.py<br/>deployment_impact.py<br/>detector.py & forecaster.py<br/>recommendations/engine.py"]
    G --> H["Outputs & Alerts<br/>data/analytics/*.parquet<br/>reporting/exporter.py<br/>reporting/alerts.py"]
    F --> I["8-Page Streamlit UI<br/>dashboard/app.py<br/>components/charts.py"]
    G --> I
    H --> I
    F --> J["FastAPI + React<br/>backend/main.py<br/>frontend/dist/"]
    G --> J
```

### 5.2 Module Interactions & Data Flow
1. **Ingestion (`data_engineering/ingestion/`):** Validates file paths against directory traversal, enforces `.csv`/`.csv.gz`/`.parquet` allowlists, computes SHA-256 hashes, appends to `logs/ingestion_ledger.jsonl`, and loads DataFrames with explicit string dtype overrides (`FOCUS_STRING_DTYPES`, `AZURE_EA_STRING_DTYPES`) so leading zeros in account IDs are preserved.
2. **Cleaning & Quality Profiling (`data_engineering/cleaning/`, `validation/`):** Standardizes timestamps and floats without dropping negative financial entries, separates AWS and Azure Parquet files into `data/processed/aws/` and `data/processed/azure/`, and generates per-dataset quality JSONs plus `provider_filter_audit.json`.
3. **FOCUS 1.0 Standardization (`data_engineering/focus_normalization/`):** Normalizes casing variants (`'usage' -> 'Usage'`), extracts JSON `Tags` keys (`tag_application`, `tag_environment`, `tag_business_unit`, `tag_cost_center`), joins Azure Actual + Amortized + Reference lookups, validates against `FOCUS_1_0_REQUIRED_COLUMNS`, and writes Snappy Parquet to `data/normalized/`.
4. **DuckDB + dbt Core (`analytics/dbt/`, `analytics/duckdb/`):** Materializes 8 staging views and 29 base tables (`fact_*`, `dim_*`, `int_*`, `mart_*`) in `finopsflow.duckdb`, verified by 76 automated dbt tests.
5. **Analytics, ML & Alerts (`unit_economics/`, `models/`, `recommendations/`, `reporting/`):** Computes billing-only & telemetry-integrated unit economics, runs Isolation Forest & OLS Linear Regression (persisting `.joblib` models and `data/analytics/` Parquet/JSON), evaluates deployment impact, and optionally dispatches deduplicated webhook alerts.
6. **Presentation (`dashboard/`, `backend/`):** Streamlit reads DuckDB (`read_only=True`) via `queries.py` and renders 8 interactive pages with currency display conversion, Sankey & Waterfall Plotly figures, and CSV/XLSX downloads. FastAPI exposes equivalent JSON REST endpoints for programmatic access and the pre-built React bundle.

---

## Chapter 6: Technology Stack

Verified directly from `requirements.txt` and repository source modules:

| Component | Version (`requirements.txt`) | Purpose & Where Used | Why Selected & Alternatives Considered |
|---|---|---|---|
| **Python** | `3.12.10` (`.venv`) | Core programming language across all modules | Native support for Arrow, DuckDB, scikit-learn, FastAPI, and Streamlit in one runtime. |
| **Pandas** | `>=2.2,<2.4` | DataFrame cleaning, date/numeric parsing, tag JSON parsing, joins | Rich CSV/GZIP parsing and tabular validation ergonomics vs. Polars (chosen for broad ecosystem compatibility with scikit-learn/Streamlit). |
| **NumPy** | `>=2.0,<2.3` | Vectorized masks (`np.where`), deterministic RNG (`default_rng`), MAPE guards | Fast numerical operations without Python row loops. |
| **Apache Arrow / PyArrow** | `>=18.0,<20.0` | Parquet reading/writing (`pq.read_table`, `to_parquet(..., engine="pyarrow")`) | Efficient columnar serialization (`6.13 MB` Snappy Parquet for 100K rows) and direct DuckDB scanning. |
| **Snappy Parquet** | Format via PyArrow | Analytical storage in `data/processed/`, `data/normalized/`, `data/analytics/` | Columnar storage with fast decompression and schema preservation compared to raw CSV. |
| **DuckDB** | `>=1.1,<1.4` | In-process OLAP SQL database (`finopsflow.duckdb`, `queries.py`) | Sub-second (`57–143 ms`) analytical SQL without managing external Spark, ClickHouse, or Postgres servers. |
| **dbt Core (`dbt-duckdb`)** | `>=1.9,<1.10` | SQL DAG modeling, lineage, schema & singular financial tests (`analytics/dbt/`) | Enforces clean staging/intermediate/mart separation and automated reconciliation tests; SQL models are portable to Snowflake/BigQuery later. |
| **scikit-learn & SciPy** | `scikit-learn>=1.5,<1.7`, `scipy>=1.14,<1.19` | `StandardScaler`, `IsolationForest`, `LinearRegression`, `MAE`/`RMSE` | Lightweight, transparent, reproducible (`random_state=42`) ML without deep-learning overhead on 19–30 day series. |
| **Joblib** | `>=1.4,<1.5` | Persist trained pipelines (`models/saved_models/*.joblib`) | Fast serialization of scikit-learn `Pipeline` and metadata dictionaries. |
| **Plotly** | `>=5.24,<7.5` | Interactive charts (`go.Sankey`, `go.Waterfall`, `px.bar`, `go.Scatter`) | Supports complex FinOps financial flow diagrams and light/dark theming natively in Streamlit. |
| **Streamlit** | `>=1.40,<1.70` | Primary 8-page interactive BI dashboard (`dashboard/app.py`) | Enables rapid Python-first analytical UI development and automated UI smoke testing via `AppTest`. |
| **OpenPyXL** | `>=3.1,<3.2` | In-memory `.xlsx` Excel workbook export (`reporting/exporter.py`) | Native Excel output with timezone stripping for business users. |
| **FastAPI, Pydantic, Uvicorn** | `fastapi>=0.115,<0.116`, `pydantic>=2.10,<2.11`, `uvicorn[standard]>=0.32,<0.35` | Optional REST API (`/api/*`, Swagger `/docs`, What-If simulator) | High-performance typed API layer supporting the built React bundle (`frontend/dist/`). |
| **httpx & python-dotenv** | `httpx>=0.28,<0.29`, `python-dotenv>=1.0,<1.1` | Dataset streaming downloads, `.env` loading, optional webhook POSTs | Clean HTTP timeouts and exception handling (`reporting/alerts.py`, `dataset_downloader.py`). |
| **Pytest** | `>=8.3,<9.0` | Automated test framework (`tests/*.py`, 44 tests) | Standardized Python testing across ingestion, SQL, unit economics, ML, FastAPI, and Streamlit. |

---

## Chapter 7: Data Engineering Pipeline

This chapter traces the pipeline in strict execution order.

### 7.1 Stage 1: Discovery & Download (`data_engineering/ingestion/dataset_downloader.py`)
- `ensure_directory_structure()` creates `data/raw/{aws,azure,focus}`, `data/reference/`, `data/telemetry/`, `data/processed/`, `data/analytics/`, `docs/`, and `logs/`.
- `discover_and_download_datasets()` queries GitHub API for `FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data/contents/FOCUS-1.0`, verifies/downloads `focus_sample_100000.csv.gz` and `focus_sample_10000.csv`, streams the first `1,000,000` genuine rows of `focus_data_table.csv.gz` via `_stream_gzip_csv_rows()`, copies Microsoft FinOps Toolkit reference CSVs into `data/reference/`, writes static FX rates (`_write_reference_currency_rates`), and outputs `data/raw/download_manifest.json`.

### 7.2 Stage 2: Safe Ingestion & SHA-256 Ledger (`base_ingestor.py`, `ingest_datasets.py`)
- `validate_safe_source_path(file_path, allowed_root)` blocks path traversal (`outside allowed root`), empty files (`0 bytes`), and non-allowlisted suffixes (only `.csv`, `.csv.gz`, `.parquet` allowed).
- `read_csv_safely()` and `read_parquet_safely()` compute `compute_sha256(resolved)`, measure ingestion duration and DataFrame memory (`df.memory_usage(deep=True)`), and return a `LoadedSourceFile` dataclass.
- `check_duplicate_ingestion()` and `record_ingestion_event()` append immutable JSONL audit records to `logs/ingestion_ledger.jsonl`.
- `ingest_focus_sample()`, `ingest_azure_ea_billing()`, and `ingest_reference_table()` enforce `FOCUS_STRING_DTYPES` and `AZURE_EA_STRING_DTYPES` so identifiers like `BillingAccountId` and `SubscriptionId` never suffer integer truncation.

### 7.3 Stage 3: Data Cleaning & Financial Preservation (`data_engineering/cleaning/cleaner.py`)
`clean_billing_dataframe(df, dataset_key, deduplicate_exact_rows=False, ...)` executes 10 deterministic steps recorded in `CleaningReport`:
1. **Missing-Value Analysis:** Counts nulls per column without inventing values (`908,640` total null cells across `33` columns in `focus_sample_100k`).
2. **Duplicate Detection:** Checks full-row duplicates (`0` detected in `focus_sample_100k` and `azure_ea_actual`). `deduplicate_exact_rows` defaults to `False` so identical-attribute financial line items are not mistakenly dropped.
3. **Date Standardization:** Dynamic column detection (`_detect_columns`) parses date columns via `pd.to_datetime(..., errors="coerce")` and flags unparseable non-null dates (`UNPARSEABLE_DATE`).
4. **Numeric Validation & Negative Preservation:** Converts cost and usage columns to `float64`; preserves all negative values (`1,925` negative cost rows in `focus_sample_100k`; `40,143` in `azure_ea_actual`) rather than dropping credits/adjustments.
5. **Currency Validation:** Normalizes ISO codes (`.str.strip().str.upper()`) and tracks `MISSING_CURRENCY` (`4` rows in `focus_sample_100k`) without mixing currencies.
6. **Invalid / Rejected Record Flagging:** Sets `dq_cleaning_status` (`clean` vs `flagged_invalid`) and `dq_cleaning_reason`. Hard structural corruptions (`unparseable_date_mask | non_numeric_mask`) are counted in `rejected_rows_count` (`0` in both datasets), and flagged sample rows are written to `data/reports/cleaning_report_<key>.json`.
7. **Resource ID Validation:** Adds `dq_has_resource_id` (`91,545` valid / `8,455` missing in `focus_sample_100k`; `135,253` valid / `0` missing in `azure_ea_actual`).
8. **Line-Item IQR Outlier Flagging:** Computes `Q1 - 1.5*IQR` and `Q3 + 1.5*IQR` on the primary cost column, adding `dq_is_cost_iqr_outlier` (`23,176` rows flagged in `focus_sample_100k` due to skewed heavy-tail cloud line items; preserved for audit).
9. **Parquet Output & Provider Separation (`run_phase2.py`):** Writes Snappy Parquet via PyArrow to `data/processed/cleaned_focus_sample_100k.parquet`, splits AWS (`94,351` rows) into `data/processed/aws/aws_focus_cleaned.parquet`, splits Azure (`4,964` rows) into `data/processed/azure/azure_focus_cleaned.parquet`, cleans `azure_ea_actual` & `azure_ea_amortized` into `data/processed/azure/`, and writes `data/reports/provider_filter_audit.json`.

### 7.4 Stage 4: Structural Validation & Quality Profiling (`file_validator.py`, `quality_profiler.py`)
- `validate_ingested_dataset()` validates required columns per `input_kind` (`REQUIRED_COLUMNS_BY_KIND`), date parsability, numeric parsability, and primary-key uniqueness (`Id` for FOCUS).
- `profile_dataset()` and `build_compatibility_matrix()` generate `data/reports/phase2_quality_bundle.json`, `compatibility_matrix.json`, and `DATA_QUALITY_SUMMARY.md`, explicitly marking user-level metrics as `Unavailable` from raw billing exports alone.

---

## Chapter 8: FOCUS Standardization Engine

### 8.1 Validation vs. Raw Provider Normalization
FinOpsFlow (`data_engineering/focus_normalization/`) strictly distinguishes between:
- **FOCUS Compliance Validation (`normalize_focus_sample`):** `focus_sample_100k` is already FOCUS 1.0 formatted upstream. FinOpsFlow validates all 44 columns, normalizes `2` lowercase `'usage'` rows to `'Usage'` (`dq_charge_category_normalized`), casts timestamps/floats, parses JSON `Tags` into 4 nullable helper columns, and preserves `61,920` rows where `EffectiveCost == 0` while `BilledCost != 0` and `1,509` negative `Usage` rows.
- **Raw Provider Normalization:** Demonstrated on native Microsoft Azure EA exports (`normalize_azure_ea_to_focus`) and AWS CUR 1.0/2.0 (`map_aws_cur_dataframe`, `normalize_aws_cur_to_focus`).

### 8.2 Actual FOCUS 1.0 Schema & Rules (`focus_schema.py`)
- **14 Required Columns (`FOCUS_1_0_REQUIRED_COLUMNS`):** `BilledCost`, `BillingAccountId`, `BillingCurrency`, `BillingPeriodEnd`, `BillingPeriodStart`, `ChargeCategory`, `ChargePeriodEnd`, `ChargePeriodStart`, `EffectiveCost`, `InvoiceIssuerName`, `ProviderName`, `PublisherName`, `ServiceCategory`, `ServiceName`.
- **Allowed Enum Domains:**
  - `ALLOWED_CHARGE_CATEGORIES = {"Usage", "Purchase", "Credit", "Adjustment", "Tax"}`
  - `ALLOWED_PRICING_CATEGORIES = {"Standard", "Committed", "Dynamic", "Other"}`
- **Temporal Validation:** Flags any row where `ChargePeriodEnd < ChargePeriodStart` (`period_order_violations`). Both `focus_sample_100k` and `azure_ea_demo` have `0` period violations and `0` missing required columns.

### 8.3 Microsoft Azure EA -> FOCUS 1.0 Mapping (`normalizer.py` & `mapping_config.py`)
`normalize_azure_ea_to_focus()` combines `EA-Cost-Actual.csv` (`135,253` rows) and `EA-Cost-Amortized.csv` (`135,271` rows):
1. Splits `Actual` into `Usage` + `Purchase` and `Amortized` into `Usage` + `UnusedSavingsPlan`.
2. Joins `Actual Usage` to `Amortized Usage` `one_to_one` on `["Date", "SubscriptionId", "ResourceId", "MeterId", "Quantity", "PricingModel", "ReservationId", "benefitId", "_row_seq"]`.
3. **Cost Mapping:**
   - `Usage` rows: `BilledCost = Actual.CostInBillingCurrency`, `EffectiveCost = Amortized.CostInBillingCurrency` (fallback to Actual when non-amortized).
   - `Purchase` rows (upfront commitment purchases): `BilledCost = Actual.CostInBillingCurrency`, `EffectiveCost = 0.0` (preventing double counting with amortized usage).
   - `UnusedSavingsPlan` rows: `BilledCost = 0.0` (already billed upfront), `EffectiveCost = Amortized.CostInBillingCurrency`.
   - `ListCost = PayGPrice * Quantity` (`0.0` for Purchase/Unused); `ContractedCost = UnitPrice * Quantity` (`0.0` for Purchase/Unused).
4. **Reference Enrichment:** Joins `PricingUnits.csv` (`AccountTypes` contains `EA` -> `DistinctUnits`, `ConsumedQuantity = Quantity * PricingBlockSize`), `Regions.csv` (lowercased `ResourceLocation` -> `RegionId`, `RegionName`), and `Services.csv` (`ConsumedService` + regex-parsed ARM `/providers/<ns>/<type>` -> `ServiceName`, `ServiceCategory`, `PublisherName`).
5. **Ground-Truth Reconciliation vs. Official `EA-Cost-FOCUS_1.0.csv`:**
   - Mapped Row Count = `135,272` vs Official = `135,272`
   - Mapped `BilledCost` = `$35,445.8590` vs Official = `$35,445.8590` (**diff = `$0.0000`**)
   - Mapped `EffectiveCost` = `$36,040.5961` vs Official = `$36,040.5961` (**diff = `$0.0000`**)

### 8.4 AWS CUR 1.0/2.0 -> FOCUS 1.0 Mapping (`map_aws_cur_dataframe`)
Supports both legacy CUR (`lineItem/UnblendedCost`) and CUR 2.0 (`line_item_unblended_cost`):
- **`BilledCost`:** Mapped from `lineItem/UnblendedCost` (`line_item_unblended_cost`).
- **`EffectiveCost`:** Mapped from `savingsPlan/SavingsPlanEffectiveCost` -> `reservation/EffectiveCost` -> `unblended` **ONLY** when `LineItemType == 'Usage'` and commitment amortization columns exist; otherwise left `NaN` on commitment rows instead of blindly copying `UnblendedCost`.
- **`ChargeCategory`:** Mapped via `AWS_LINE_ITEM_TYPE_TO_CHARGE_CATEGORY` (`Usage`/`DiscountedUsage`/`SavingsPlanCoveredUsage` -> `Usage`; `Fee`/`RIFee`/`SavingsPlan*Fee` -> `Purchase`; `Credit` -> `Credit`; `Tax` -> `Tax`; `Refund`/`EdpDiscount`/`PrivateRateDiscount` -> `Adjustment`).
- **Demonstration Fixture Audit (`demo_aws_cur_fixture.csv`):** `8` rows -> `8` FOCUS rows (`demo_aws_cur_fixture_focus_1_0.parquet`, `23` columns), pre-normalization `UnblendedCost = $35.1000` == post-normalization `BilledCost = $35.1000` (`diff = $0.0000`), `EffectiveCost = $46.9500`, and unsupported raw column `["aws_custom_legacy_tag"]` explicitly logged in `normalization_audit.json`.

---

## Chapter 9: Database and Analytical Modeling

### 9.1 DuckDB + dbt Core Architecture
FinOpsFlow uses **DuckDB** (`analytics/duckdb/finopsflow.duckdb`, `189,018,112` bytes) managed by **dbt Core (`dbt-duckdb 1.9.6` / `dbt 1.11.17`)** configured in `analytics/dbt/dbt_project.yml` and `profiles.yml` (`threads: 4`).
- **Important Technical Detail:** Staging models (`stg_focus_billing`, `stg_cloud_billing`, `stg_resource_metadata`) are materialized as `VIEW`s reading relative Parquet/CSV paths (`../../data/normalized/...`). Therefore, querying staging views directly requires `cwd = analytics/dbt/`, whereas all intermediate, fact, dimension, and mart `BASE TABLE`s (`29` tables) can be queried from any working directory!

### 9.2 Complete Layer-by-Layer Model Inventory (`37` Models Observed in DuckDB)

| Layer | Materialization | Models & Observed Row Counts |
|---|---|---|
| **Staging** (`models/staging/`) | `VIEW` (6) / `TABLE` (2) | `stg_focus_billing` (100,000), `stg_focus_aws` (94,351), `stg_focus_azure` (4,964), `stg_aws_billing` (94,351), `stg_cloud_billing` (135,272), `stg_azure_billing` (135,272), `stg_focus_cost_usage` (235,272), `stg_resource_metadata` (2,013), `stg_user_telemetry` (316, table), `stg_deployment_events` (3, table) |
| **Intermediate** (`models/intermediate/`) | `BASE TABLE` | `int_unified_cloud_cost` (235,272), `int_cloud_cost` (234,587 — AWS & Microsoft only), `int_resource_mapping` (235,272), `int_resource_cost` (45,365), `int_daily_cost_summary` (50), `int_daily_usage` (1,420) |
| **Core Analytics** (`models/analytics/`) | `BASE TABLE` | `fact_cloud_cost` (235,272), `fact_user_telemetry` (316), `dim_cloud_provider` (11), `dim_date` (50), `dim_resource` (45,329) |
| **Data Marts** (`models/marts/`) | `BASE TABLE` | `daily_cloud_cost` & `mart_daily_cloud_cost` (50), `monthly_cloud_cost` & `mart_monthly_cloud_cost` (6), `mart_provider_cost` (6), `service_cost_analysis` & `mart_service_cost` (136), `mart_resource_spend` & `mart_resource_cost` (45,443), `mart_cloud_spend` (38,644), `cost_allocation` (3,394), `unit_economics` (50), `mart_unit_economics` (4,127), `mart_anomaly_features` (49), `mart_anomaly_results` (49), `mart_cost_forecasting` (49) |

### 9.3 Key SQL Transformation Logic
- **Daily Cost Breakdown (`int_daily_cost_summary.sql`):** Computes `gross_usage_billed_cost` (`ChargeCategory = 'Usage' AND billed_cost >= 0`), `purchase_and_tax_billed_cost`, and `credits_and_adjustments_billed_cost` (`Credit`/`Adjustment` or `billed_cost < 0`) so their sum equals `total_billed_cost` exactly, and flags `is_contiguous_window` (`FALSE` on isolated `2024-03-21`, `TRUE` on the 30 Sept 2024 days and 19 June 2024 days).
- **Zero-Leakage Lag Features (`mart_anomaly_features.sql` & `mart_cost_forecasting.sql`):** Restricts strictly to `is_contiguous_window = TRUE` and computes `rolling_7d_avg_billed_cost` over `ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING` (never including the current day `t`).
- **dbt Singular Financial Tests (`analytics/dbt/tests/`):**
  1. `assert_focus_financial_consistency.sql`: Fails if `ABS(stg_billed - mart_billed) > 0.001` or `effective` differs.
  2. `assert_cost_allocation_reconciles.sql`: Fails if `ABS(alloc_billed - spend_billed) > 0.01`.
  3. `assert_unit_economics_no_multiplication.sql`: Fails if `unit_economics` row count or `SUM(total_billed_cost)` differs from `daily_cloud_cost`.
  4. `assert_no_cross_scope_contamination.sql`: Fails if `microsoft_ea_demo_account` contains non-Microsoft rows or unknown `dataset_scope` values appear.

---

## Chapter 10: Unit Economics

FinOpsFlow implements a two-tier Unit Economics Engine (`unit_economics/engine.py`) with strict zero-denominator protection (`_safe_divide`: returns `None` when `abs(denominator) <= 1e-12`).

### 10.1 Billing-Only Mode (`compute_unit_economics_summary`)
Uses genuine billing data only (no synthetic telemetry):
1. **Cost per Attributed Resource:**
   $$\text{Cost per Resource} = \frac{\sum \text{BilledCost (where } \text{has\_resource\_id} = \text{TRUE)}}{\text{COUNT(DISTINCT resource\_id where } \text{has\_resource\_id} = \text{TRUE)}}$$
   - **`focus_sample_100k`:** `$2,558.1887 / 44,603 = $0.057355 / resource` (unattributed spend `-$1,131.2663` across `8,455` rows reported separately; `$2,558.1887 + (-$1,131.2663) = $1,426.9224`).
   - **`azure_ea_demo`:** `$35,445.8590 / 725 = $48.89084 / resource` (`0` unattributed rows).
2. **Cost per GB-Month, vCPU-Hour & 1,000 Cloud-Metered Requests:** Grouped strictly by matching `consumed_unit` on `consumed_quantity > 0` (never summing Hours + GB-Months):
   - **`focus_sample_100k`:** `Cost per GB-Month = $0.061468` (`$124.0860 / 2,018.7007`), `Cost per vCPU-Hour = $0.101102` (`$25.4971 / 252.1928`), `Cost per 1K Cloud-Metered Requests = $0.002113` (`$2.6953 / 1,275,610 * 1000`).
   - **`azure_ea_demo`:** `Cost per vCPU-Hour` and `Cost per 1K Requests` are explicitly labelled `unavailable` (no matching billing units).
3. **Half-Period Cloud Cost Growth:** Second-half vs first-half contiguous billed cost (`-1.38%` net / `+42.44%` gross usage in `focus_sample_100k`).
4. **User Metrics in Strict Billing-Only Mode:** Explicitly labelled `unavailable` (`None`).

### 10.2 Demonstration Telemetry Mode (`compute_telemetry_unit_economics` & `unit_economics.sql`)
Integrates DuckDB `daily_cloud_cost` with `demo_user_activity_telemetry.csv` at strict **1:1 `(dataset_scope, charge_date)` grain** (`WHERE total_active_users > 0` excludes zero-user days):

- **Cost per Active User:** $\frac{\text{Total Daily Infrastructure Cost}}{\text{Daily Active Users}}$
- **Cost per API Call:** $\frac{\text{Total Daily Infrastructure Cost}}{\text{Total API Calls}}$
- **Cost per Premium User:** $\frac{\text{Allocated Premium Infrastructure Cost}}{\text{Daily Active Premium Users}}$

Three selectable allocation methods handle shared vs. tier-specific infrastructure:
1. **`usage_based` (Default):** $\text{Premium Cost} = \text{Day Cost} \times \frac{\text{Premium API Calls}}{\text{Total API Calls}}$; $\text{Non-Premium Cost} = \text{Day Cost} - \text{Premium Cost}$.
2. **`direct`:** Allocates tagged `prod`/`production` daily spend (`mart_cloud_spend`) directly to the Premium tier when `0 <= prod_cost <= max(day_cost, 0)`, falling back to `usage_based` on untagged datasets (`azure_ea_demo`) or net-credit inversion days.
3. **`equal`:** Clearly labelled `50% / 50%` split fallback.

### 10.3 Observed Numerical Results & 100% Reconciliation
- **`focus_sample_100k` (31 matched days, `unit_economics` mart):**
  - Avg `Cost per Premium User*` = **`$0.048917`** | Avg `Cost per Active User*` = **`$0.021829`** | Avg `Cost per API Call*` = **`$0.00031152`** (`$0.3115` per 1K API calls).
  - Cost Pool Reconciliation: `allocated_premium + allocated_non_premium` matches `matched_total_cost_pool` within `< $0.01` (`is_reconciled = True`) across all 3 methods.
- **`azure_ea_demo` (19 matched days):**
  - Avg `Cost per Premium User*` = **`$2.568558`** | Avg `Cost per Active User*` = **`$1.161885`** | Avg `Cost per API Call*` = **`$0.016420`** (`$16.4198` per 1K API calls), `is_reconciled = True`.

### 10.4 Edge Cases & Limitations
- **Zero-User Days & Missing Telemetry:** Filtered via `total_active_users > 0` and `_safe_divide` guards.
- **Negative Net-Credit Days:** On `2024-09-12` (`-$52.91`), `2024-09-17` (`-$43.10`), `2024-09-21` (`-$13.84`), `2024-09-23` (`-$1.35`), and `2024-09-30` (`-$41.61`), daily unit costs become negative because credits exceeded usage; daily growth skips non-positive base days to prevent misleading sign flips.
- **Demonstration Caveat:** Telemetry is synthetic demonstration data; real enterprise unit economics requires production API gateway & subscriber metrics.

---

## Chapter 11: Statistical Analysis and Machine Learning

### 11.1 Simple Overview: How FinOpsFlow Finds Unusual Spend and Predicts Future Costs
Instead of using a "black-box" AI model that no one can explain to a finance team, FinOpsFlow pairs **simple statistical rules** with **two lightweight scikit-learn models**:
1. **Anomaly Detection (`models/anomaly_detection/detector.py`):** Finds days, services, resources, or cloud providers whose daily spend looks unusual compared to recent history.
2. **Short-Term Cost Forecasting (`models/forecasting/forecaster.py`):** Uses Linear Regression and compares it honestly against a simple Historical Average baseline.

> **Important FinOps Rule:** An anomaly is just a **signal to check**, never automatic proof of waste, fraud, or a billing mistake.

### 11.2 Feature Engineering (`models/preprocessing/feature_builder.py`)
`load_anomaly_feature_frame()` reads contiguous daily rows from `mart_anomaly_features` (excluding the isolated `2024-03-21` row so rolling windows have no broken calendar gaps) and joins the top service and top resource per day. Seven daily features (`ANOMALY_FEATURE_COLUMNS`) are used:
- `total_billed_cost`, `gross_usage_billed_cost`, `credits_and_adjustments_billed_cost`
- `rolling_7d_avg_billed_cost` (average of the *previous* 7 days only—never peeking at today)
- `pct_change_vs_prev_day`
- `distinct_resources`, `distinct_services`

### 11.3 Isolation Forest & Statistical Baselines (`run_anomaly_detection`)
- **Model Pipeline:** `Pipeline([("scaler", StandardScaler()), ("isolation_forest", IsolationForest(n_estimators=200, contamination=0.13, random_state=42))])`.
- **How Isolation Forest Works (In Simple Words):** Imagine trying to separate one unusual day from normal days by making random splits across cost, resource count, and rolling average. Normal days sit inside a dense crowd and take many splits to isolate; unusual days sit far away and get isolated in just a few splits.
- **Statistical Checks Computed Alongside ML:**
  - **7-Day Rolling Average:** Smooth short-term baseline (`expected_baseline`).
  - **1.5× IQR Rule:** Flags days outside `[Q1 - 1.5*IQR, Q3 + 1.5*IQR]`.
  - **Z-Score:** Measures how many standard deviations a day is from the historical mean (`|z| >= 2.0`).
- **Severity Score:** `anomaly_score = max(0.0, min(1.0, 0.5 - decision_function(X)))`, saved to `models/saved_models/isolation_forest_{slug}.joblib` and `data/analytics/anomaly_results_{slug}.parquet`.

### 11.4 Granular Detectors & Verified Anomaly Results
FinOpsFlow also runs Z-score detectors at three finer levels:
- `detect_service_level_anomalies()` (`z >= 2.0`, `min_mean_cost = $0.50`)
- `detect_resource_level_anomalies()` (`z >= 2.0`, `min_mean_cost = $0.05`, top `200` attributed resources)
- `detect_provider_level_anomalies()` (`z >= 1.8`)

**Observed Results (from `data/reports/phase6_ml_and_recommendations.json`):**
- **`focus_sample_100k` (`30` contiguous days):**
  - Historical Mean = `$47.5635` | Std = `$45.4097` | IQR Bounds = `[-$48.2747, $152.8879]`
  - **4 Daily Isolation Forest Anomalies Flagged:**
    - `2024-09-12`: Actual `-$52.9145` vs Expected `$49.8527` (`z = -2.213`, `score = 0.5162`, `IsolationForest + Statistical_IQR + Statistical_ZScore` — large negative credit posting)
    - `2024-09-24`: Actual `$62.2461` vs Expected `$25.5054` (`score = 0.6296`)
    - `2024-09-27`: Actual `$129.4150` vs Expected `$43.2308` (`z = +1.803`, `score = 0.5242` — highest positive spend day)
    - `2024-09-30`: Actual `-$41.6073` vs Expected `$67.4837` (`z = -1.964`, `score = 0.5509` — month-end credit adjustment)
  - Granular Spikes Detected: `18` service-level, `29` resource-level, `9` provider-level.
- **`azure_ea_demo` (`19` contiguous days):**
  - Historical Mean = `$1,865.5715` | **3 Daily Anomalies Flagged** (`2024-06-10` `$1,935.66`, `2024-06-15` `$1,903.59`, `2024-06-19` `$1,131.68` with `z = -4.126`), plus `21` service-level, `201` resource-level, and `1` provider-level spike.

### 11.5 Linear Regression Forecasting & Honest Evaluation (`run_cost_forecasting`)
- **Chronological Split (Zero Data Leakage):** Trains strictly on earlier days and tests on the final `7` days (`focus_sample_100k`) or `5` days (`azure_ea_demo`) using `["day_index", "day_of_week", "lag_1_cost", "rolling_7d_avg_cost"]`.
- **Safe MAPE Guard (`_safe_mape`):** Returns `None` whenever any test day has cost `<= 0` (preventing division-by-zero or exploding percentage errors on negative credit days).
- **Measured Evaluation Results:**
  - `focus_sample_100k` Net Billed Cost: Linear Regression `MAE = $59.9088`, `RMSE = $69.3988` vs Historical Average `MAE = $41.8070`, `RMSE = $54.9613` (`MAPE = None` due to `-$41.61` on Sept 30). **Baseline beat Linear Regression** because discretionary credits cannot be predicted from a short 22-day trend.
  - `focus_sample_100k` Companion Gross Usage (all positive): Linear Regression `MAE = $31.2785`, `RMSE = $35.7801`, `MAPE = 29.29%` vs Baseline `MAE = $46.5841`, `RMSE = $53.7362`, `MAPE = 32.89%` (**Linear Regression beat baseline**).
  - `azure_ea_demo` Net Billed Cost: Linear Regression `MAE = $176.0645`, `MAPE = 15.05%` vs Baseline `MAE = $157.5186`, `MAPE = 13.83%`.
- **30-Day Forecast Limit:** Explicitly marked `unsupported` because 19–30 days cannot capture monthly seasonality (`>= 60–90` days required).
- **Proposed vs Implemented:** All daily/service/resource/provider detectors and Linear Regression are fully implemented; deep-learning/Prophet multi-month seasonal models remain future scope.

---

## Chapter 12: Deployment Impact Analysis

### 12.1 Purpose & Data Sources (`analytics/deployment_impact.py`)
Teams often ask: *"Did last week's software release increase our cloud bill or our cost per user?"* Because public billing exports do not contain CI/CD release logs, FinOpsFlow reads clearly labelled demonstration events from `data/telemetry/demo_deployment_events.csv` (`stg_deployment_events`: `2024-09-15`, `2024-09-22`, `2024-06-10`).

### 12.2 How Before-and-After Comparison Works (`analyze_deployment_impact`)
For a selected `deployment_date` and `window_days` (default `±5` days):
1. Queries `unit_economics` across `[deploy_date - window_days, deploy_date + window_days - 1]`, splitting rows into **Before** (`< deploy_date`) and **After** (`>= deploy_date`).
2. Queries `fact_cloud_cost` for top **service changes** and **resource changes** between the two windows.
3. Computes percentage changes for daily billed cost, gross usage cost, active users, API calls, cost per active user, and cost per premium user.

**Observed Run on `focus_sample_100k` (`2024-09-15`, ±5 days):**
- **Before:** Avg Daily Billed = `$50.3234` | Gross Usage = `$101.1656` | Active Users* = `2,221.2` | API Calls* = `146,098` | Cost/Active User* = `$0.023385` | Cost/Premium User* = `$0.051774`
- **After:** Avg Daily Billed = `$47.0088` (`-6.59%`) | Gross Usage = `$117.2108` (`+15.86%`) | Active Users* = `2,217.6` (`-0.16%`) | API Calls* = `170,282` (`+16.55%`) | Cost/Active User* = `$0.021403` (`-8.48%`) | Cost/Premium User* = `$0.048324` (`-6.66%`)

### 12.3 Clearly Labelled +40% Cost-per-Customer Demonstration Scenario
`build_40pct_cost_per_customer_demo_scenario()` models a simulated `+40.0%` cost-per-customer increase over the dataset's observed pre-deployment baseline (`$50.3234/day` -> `$70.4528/day`; `Cost/Active User` `$0.023385` -> `$0.032739`, `+40.0%`; `Cost/Premium User` `$0.051774` -> `$0.072484`, `+40.0%`) while active users remain flat (`0.0%`). It displays simulated service drivers and FinOps triage steps, explicitly tagged `is_demonstration_scenario = True` so it is never mistaken for a real billing finding.

### 12.4 Causal Interpretation Limitations
Every result returns a mandatory `causal_caveat`: **a deployment occurring before a cost change is only a temporal correlation.** Proving true causation requires runtime APM traces, container scaling logs, and utilization telemetry.

---

## Chapter 13: Cost Allocation and Recommendations

### 13.1 Cost Allocation Methodology (`analytics/dbt/models/marts/cost_allocation.sql` & `unit_economics/engine.py`)
`cost_allocation.sql` classifies every billing line item into three transparent buckets:
1. **`Direct (Tagged Ownership)`:** `tag_business_unit` or `tag_cost_center` is present (`67,887` rows / `$2,449.3898` in `focus_sample_100k`; `135,253` rows / `$35,445.8590` in `azure_ea_demo`).
2. **`Usage-Attributed (ResourceId Only)`:** `resource_id IS NOT NULL` without BU/cost-center tags (`26,259` rows / `$115.5353` in `focus_sample_100k`).
3. **`Equal / Unallocated Shared Pool`:** Neither tags nor `ResourceId` present (`5,854` rows / `-$1,138.0027` in `focus_sample_100k`).

**Reconciliation Check:** `$2,449.3898 + $115.5353 + (-$1,138.0027) = $1,426.9224`, matching `mart_cloud_spend` to `$0.0000`!

### 13.2 Sankey & Waterfall Visualizations (`dashboard/components/charts.py`)
- **Sankey Cost Flow (`build_cost_allocation_sankey`):** Traces positive gross spend across 5 stages:
  `Cloud Provider -> Top Services -> Business Unit -> Allocation Method -> Unit Economics Tier (Premium vs Non-Premium [Demo])`. Because Plotly Sankey requires positive link weights, negative credits are reported separately in the accompanying reconciliation note.
- **Waterfall Bridge (`build_cost_waterfall_figure`):** Shows `Gross Usage Spend` + `Purchases & Tax` + `Credits & Adjustments (negative)` = `Net Billed Cost`, verifying `abs(bridge_sum - net_billed) < 0.02`.

### 13.3 Rule-Based Recommendations Engine (`recommendations/engine.py`)
`generate_recommendations()` evaluates 5 deterministic rules grounded in DuckDB & Isolation Forest outputs (generating `8` recommendations for `focus_sample_100k` and `4` for `azure_ea_demo`):
- `REC-ANOMALY-SPIKE`: Highest positive Isolation Forest spike day.
- `REC-SVC-SPIKE-*`: Services where `peak_day_cost > 2.2 * mean_day_cost` (and `mean > $0.50`).
- `REC-HIGH-RES-*`: Single highest-cost attributed resources.
- `REC-DEV-ENV`: Spend tagged `environment='dev'` (`$1,668.67` in `focus_sample_100k`).
- `REC-TAGGING-GOV`: Percentage of untagged rows (`>= 1%` threshold).
- **Epistemic Integrity:** `estimated_savings` is set to `None`, and `CPU/Memory Idle Rightsizing` is explicitly listed under `unavailable_rule_categories` because billing data lacks CPU/RAM metrics.

### 13.4 Optional Webhook Alert System (`reporting/alerts.py`)
- Reads `FINOPSFLOW_WEBHOOK_URL` from environment variables (never hardcoded).
- Generates SHA-256 `event_key`s to skip duplicate alerts (`skipped_duplicate`), supports `test_mode=True` dry-runs without a URL, skips gracefully when unconfigured (`skipped_unconfigured`), catches network/HTTP exceptions, and logs every attempt to `logs/alert_notifications.jsonl`.

---

## Chapter 14: Dashboard Documentation

FinOpsFlow provides an **8-page Streamlit + Plotly enterprise dashboard** (`dashboard/app.py`, `dashboard/theme.py`, `dashboard/pages_impl/`) supporting Light and Dark Navy/Blue/Teal themes, currency switching (`USD`, `INR`, `EUR`, `GBP`, `JPY`), and global sidebar filters (`Organization Dataset Scope`, `MVP Scope: AWS & Azure Only` checkbox, `Date From/To`, `Cloud Provider`, `Service`, `Resource ID`, `Region`, `Charge Category`, `Environment`, `User Type`).

| # | Page (`File`) | Purpose & Key Elements | Data Sources & Calculations |
|---|---|---|---|
| 1 | **Executive Overview** (`p1_executive_overview.py`) | High-level spend & unit economics snapshot: 6 KPIs (`Total Cloud Cost`, `AWS Cost`, `Azure Cost`, `Cost/Premium User*`, `Cost/Active User*`, `Cost/1K API Calls*`), Monthly stacked bar, Provider donut, Top 10 Services horizontal bar, Daily Billed vs Effective line chart, and **Recent Anomaly Summary** table. | `query_filtered_spend_summary()`, `compute_telemetry_unit_economics()`, `get_anomalies_payload()` |
| 2 | **Cloud Cost Analysis** (`p2_cloud_cost_analysis.py`) | Deep spend exploration across 6 tabs: Daily & Monthly, **Weekly Expenditure**, Service-Wise, Resource-Wise, Region-Wise, and **Charge Category, Credits & Effective Cost**, plus a scope-transparent AWS vs Azure comparison table. | `spend_data` (`daily`, `weekly`, `monthly`, `by_service`, `by_resource`, `by_region`, `by_charge_category`) |
| 3 | **Unit Economics** (`p4_unit_economics.py`) | Selectable cost allocation method (`usage_based`, `direct`, `equal`), 5 KPIs, live allocation pool reconciliation banner, daily user-cost trend & tier stack charts, monthly summary, and strict **Billing-Only Technical Unit Economics** table (`Cost/Resource`, `Cost/GB-Month`, `Cost/vCPU-Hour`). | `compute_telemetry_unit_economics()`, `compute_unit_economics_summary()` |
| 4 | **Anomaly Detection** (`p5_anomaly_detection.py`) | 5 KPIs, Daily Observed vs 7d Rolling Average chart with diamond anomaly markers, and 5 tabs: Daily Anomalies (score, baseline, method, investigation), Service Spikes, **Resource Spikes**, **Provider Shifts**, and **Webhook Alerts** (Dry-Run Test Mode + live dispatch + log viewer). | `get_anomalies_payload()`, `detect_service_level_anomalies()`, `detect_resource_level_anomalies()`, `detect_provider_level_anomalies()`, `dispatch_anomaly_alerts()` |
| 5 | **Deployment Impact** (`p8_deployment_impact.py`) | Dedicated release impact page with 2 tabs: (1) Observed + Demo Telemetry before/after comparison (`±3–10` day slider, 5 KPIs with `%` deltas, before/after bar chart, top service/resource shifts, recommendations, causal caveat); (2) Clearly labelled **+40% Cost per Customer Demonstration Scenario**. | `list_deployment_events()`, `analyze_deployment_impact()`, `build_40pct_cost_per_customer_demo_scenario()` |
| 6 | **Cost Allocation** (`p6_cost_allocation.py`) | 100% reconciliation banner, **Sankey Cost Flow Diagram**, **Waterfall Expenditure Bridge**, Business-Unit & Environment bar charts, Allocation Method donut, and Resource Ownership / Cost Center tables. | `query_cost_allocation_summary()`, `build_cost_allocation_sankey()`, `build_cost_waterfall_figure()` |
| 7 | **FOCUS Data Quality** (`p3_focus_standardization.py`) | Dynamically queried 6-KPI health strip (Total Rows, AWS, Azure, Clean Rows, Flagged Audit Rows, Duplicates), MVP Provider Filter Audit banner (`100,000 -> 99,315`), Azure EA `$0.0000` reconciliation metrics, Missing Values table, Mapping Rules, Flagged Records, and **Raw AWS CUR Demo Audit**. | `get_focus_standardization_payload()`, `query_by_provider()`, `get_data_quality_payload()`, `provider_filter_audit.json`, `normalization_audit.json` |
| 8 | **Data Management** (`p7_data_management.py`) | Interactive `.csv`/`.csv.gz`/`.parquet` file uploader & profiler, Registered Datasets quality table, Download Manifest viewer, **Ingestion & Processing Ledger (`logs/ingestion_ledger.jsonl`)**, and on-demand **CSV & Excel (`.xlsx`)** report downloads. | `handle_billing_upload()`, `get_data_quality_payload()`, `DEFAULT_LEDGER_PATH`, `export_report_bytes()` |

### 14.1 Captured Live Dashboard Screenshots (`http://127.0.0.1:8501`)

![Executive Overview](screenshots/01_executive_overview.png)
*Figure 14.1: Page 1 — Executive Overview showing Total Cloud Cost ($1,426.92), AWS ($833.61), Azure ($567.21), Unit Economics KPIs, Monthly Trend, and Provider Distribution.*

![Cost Allocation Sankey and Waterfall](screenshots/02_cost_allocation_sankey_waterfall.png)
*Figure 14.2: Page 6 — Cost Allocation showing 100% reconciliation, 5-stage Sankey Cost Flow, and Expenditure Waterfall Bridge.*

![Anomaly Detection](screenshots/03_anomaly_detection.png)
*Figure 14.3: Page 4 — Cloud Cost Anomaly Detection showing 4 Isolation Forest daily anomalies, 18 service spikes, 29 resource spikes, and 7-day rolling baseline.*

![Deployment Impact Analysis](screenshots/04_deployment_impact.png)
*Figure 14.4: Page 5 — Deployment Impact Analysis showing ±5-day before/after comparison around 2024-09-15, causal caveat, and top service/resource shifts.*

---

## Chapter 15: Testing and Validation

### 15.1 Two-Layer Automated Verification Strategy
FinOpsFlow combines **dbt data warehouse tests** (`analytics/dbt/`) with **Pytest unit, integration, API, and UI tests** (`tests/`).

### 15.2 dbt Core Tests (Executed & Verified: `76/76 PASS` in `3.10s`)
Command executed from `analytics/dbt/`: `..\..\.venv\Scripts\dbt.exe test --profiles-dir .`
- **Schema Tests (`models/schema.yml`, 72 tests):** `not_null`, `unique`, and `accepted_values` across staging (`stg_focus_billing`, `stg_focus_aws`, `stg_focus_azure`, `stg_cloud_billing`, `stg_user_telemetry`), intermediate (`int_unified_cloud_cost`, `int_cloud_cost`, `int_resource_cost`, `int_daily_usage`), facts/dims, and marts (`mart_*`, `cost_allocation`, `unit_economics`).
- **Singular Financial & Scope Tests (`analytics/dbt/tests/`, 4 tests):**
  - `assert_focus_financial_consistency.sql` — **PASS**
  - `assert_cost_allocation_reconciles.sql` — **PASS**
  - `assert_unit_economics_no_multiplication.sql` — **PASS**
  - `assert_no_cross_scope_contamination.sql` — **PASS**

### 15.3 Pytest Suite (Executed & Verified: `44/44 PASS` in `106.17s`)
Command executed from `FinOpsFlow/`: `.\.venv\Scripts\python.exe -m pytest tests -v`

| Test File | Tests | Key Verifications |
|---|---:|---|
| `tests/test_phase2_ingestion_validation.py` | 6 | Organization scope separation, path traversal rejection, 100K FOCUS & 135K Azure EA ingestion/checksums, invalid date/cost detection, unavailable user metrics |
| `tests/test_phase3_focus_normalization.py` | 4 | 100K FOCUS preservation (`$1,426.9224` Billed / `$914.60` Effective), Azure EA `$0.00` diff reconciliation, AWS CUR `UnblendedCost` vs `EffectiveCost` rule, inverted period flagging |
| `tests/test_phase4_analytics_dbt.py` | 4 | End-to-end `dbt run` & `dbt test`, exact DuckDB vs Parquet totals, all query dimensions, invalid scope error |
| `tests/test_phase5_unit_economics.py` | 4 | Zero-denominator `_safe_divide` guard, `44,603` attributed resources reconciliation, unavailable unit flagging on Azure EA, unit trends |
| `tests/test_phase6_ml_recommendations.py` | 3 | Isolation Forest + `.joblib`, chronological train/test split & MAPE null-guard, recommendation integrity (`estimated_savings is None`) |
| `tests/test_phase7_fastapi.py` | 4 | Health/Swagger `/docs`, filtered API totals, zero host OS path leaks (`C:\Users\...`), upload security & normalization |
| `tests/test_phase9_integration.py` | 2 | Cross-layer consistency across Phase 3/4/5/6/FastAPI and React `frontend/dist/index.html` existence |
| `tests/test_improvements.py` | 5 | Filtered overview vs daily bridge reconciliation, upload MD/JSON reports, anomaly resource attribution, read-only What-If simulator, report exports |
| `tests/test_master_requirements.py` | 12 | Docs/telemetry, Parquet ledger, negative credit preservation, AWS CUR e2e, telemetry unit economics reconciliation (`usage_based`, `direct`, `equal`), FX math, deployment impact, service/resource/provider anomalies, CSV/XLSX exports, AWS/Azure Parquet split, weekly/charge-category/MVP filters, `+40%` demo scenario, Sankey/Waterfall reconciliation, webhook alerts (test mode/unconfigured/failure), and **8-page Streamlit `AppTest` render** |

**Total:** **44 passed, 0 failed** (1 deprecation warning from Starlette `anyio.abc.BlockingPortal`).

---

## Chapter 16: Performance and Scalability

### 16.1 Genuine-Data Benchmark (`scripts/run_performance_benchmark.py`)
Measured using `tracemalloc` and `time.perf_counter()` on genuine FinOps Foundation FOCUS 1.0 rows (no synthetic duplication):

| Scale | Rows | Ingestion (s) | Cleaning + Snappy Parquet (s) | DuckDB Query (s) | Total (s) | Peak Memory (MB) | Parquet Size (MB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **100K** | 100,000 | 3.7748 | 3.0219 | **0.0456** | 6.8423 | 135.92 | 6.13 |
| **500K** | 500,000 | 14.7628 | 15.1983 | **0.1437** | 30.1048 | 635.68 | 32.10 |
| **1M** | 1,000,000 | 24.4202 | 21.6567 | **0.0741** | 46.1510 | 1,264.61 | 66.25 |

### 16.2 DuckDB Analytical Query Latencies (`data/reports/phase4_sql_benchmark.json`)
- **Full Pipeline (`scripts/run_pipeline.py`):** `98.77s` (`dbt run = 26.807s`, `dbt test = 12.424s`, `finopsflow.duckdb = 189,018,112` bytes).
- **Sub-Second Interactive Queries:** All 11 DuckDB mart queries run in **`64.6–142.8 ms`** on `focus_sample_100k` and **`57.1–139.8 ms`** on `azure_ea_demo` (Overview: `142.83 ms` / `139.80 ms`; Daily: `73.87 ms` / `66.11 ms`; Weekly: `85.12 ms` / `70.83 ms`; Monthly: `102.57 ms` / `72.07 ms`).

### 16.3 Bottlenecks & Limitations
- **Memory Scaling in Pandas:** Processing `1M` rows in Pandas peaks at `1,264.61 MB` (~1.26 GB) RAM during CSV parsing and JSON tag string operations (`_extract_tag_helper_columns` uses a Python row loop). Streaming directly with PyArrow/DuckDB `read_csv_auto` or vectorized JSON extraction would reduce memory for 5M–10M+ row files.
- **10M-Row Workload Note:** Not executed locally because no 10M-row sample file was downloaded and FinOpsFlow strictly forbids duplicating genuine rows to fabricate larger benchmarks.

---

## Chapter 17: Security and Configuration

- **Environment Variables & `.env.example`:** All paths and runtime options (`FINOPSFLOW_DATA_DIR`, `FINOPSFLOW_ACTIVE_DATASET`, `FINOPSFLOW_DUCKDB_PATH`, `FINOPSFLOW_API_HOST`, `FINOPSFLOW_CORS_ORIGINS`, `FINOPSFLOW_WEBHOOK_URL`) are configurable via `.env` (loaded via `python-dotenv` in `backend/main.py`). No real secrets exist in the repository.
- **`.gitignore` Protection:** Excludes `.env`, `.venv/`, `__pycache__/`, `data/raw/`, `data/processed/`, `data/normalized/`, `*.duckdb`, `analytics/dbt/target/`, and `models/saved_models/*.joblib` so credentials and large generated data artifacts are never pushed to GitHub.
- **Ingestion & Upload Security:** `validate_safe_source_path()` blocks directory traversal (`../`) outside `allowed_root`; `handle_billing_upload()` strips filenames with `Path(filename).name`, enforces a `50 MB` limit (`MAX_UPLOAD_BYTES`), validates `upload_id` against `^[a-f0-9]{12,32}$`, and `_sanitize_paths()` strips host OS paths (`C:\Users\...`) from API JSON responses (verified by `test_ml_recommendations_data_quality_and_no_host_path_leak`).
- **Webhook Security:** `reporting/alerts.py` never logs or hardcodes `FINOPSFLOW_WEBHOOK_URL` and fails safely on timeouts or unreachable endpoints.

---

## Chapter 18: Limitations and Future Scope

| Category | Status in FinOpsFlow |
|---|---|
| **Fully Implemented Features** | FOCUS 1.0 ingestion, SHA-256 ledger, financial cleaning (negative credit preservation), AWS+Azure Parquet separation, Azure EA & AWS CUR normalization, 37 dbt models + 76 tests, DuckDB OLAP queries (including weekly & charge category), billing-only unit economics, Isolation Forest + service/resource/provider spike detection, What-If simulator, Sankey & Waterfall charts, CSV/XLSX export, optional webhook alerts, 8-page Streamlit app, FastAPI backend, 44 Pytest tests. |
| **Partially Implemented Features** | Short-horizon forecasting (7-day projection works; 30-day seasonal forecasting is intentionally blocked on 19–30 day histories); live AWS CUR ingestion (schema mapper & demo fixture tested, while production S3 bucket ingestion requires payer credentials). |
| **Demonstration-Only Functionality** | `demo_user_activity_telemetry.csv`, `demo_deployment_events.csv`, `+40%` cost-per-customer deployment scenario, `demo_aws_cur_fixture.csv` (8 rows), and `Untagged [Demo Allocation Pool]` / `Unit Econ Tier [Demo]` labels in the Sankey flow. |
| **Missing / Not Included** | Live cloud API connectors (AWS Cost Explorer / Azure Cost Management API), live production APM/CPU/RAM utilization telemetry, multi-month seasonality (> 90 days), automated FX rate polling, and 10M-row local benchmark execution. |
| **Future Scope** | Connect live AWS CUR 2.0 S3 Parquet exports + Azure Exports, integrate Prometheus/Datadog CPU/memory & API gateway metrics, replace static `currency_rates.csv` with daily FX feeds, vectorize JSON tag extraction via DuckDB `json_extract_string` for 10M+ scaling, and add user authentication/RBAC for multi-team deployment. |

---

## Chapter 19: Conclusion

FinOpsFlow demonstrates how modern open-source data engineering tools (**Python, PyArrow, Parquet, DuckDB, dbt Core, scikit-learn, Plotly, Streamlit**) can turn complex multi-cloud billing records into an auditable, sub-second FinOps intelligence engine. Rather than presenting unverified numbers or synthetic shortcuts, every layer enforces financial discipline—preserving negative credits, keeping `BilledCost` distinct from `EffectiveCost`, preventing join multiplication, reconciling 100% of allocated pools, and transparently separating genuine billing datasets from clearly labelled demonstration telemetry.

---

## Chapter 20: Technical Appendix

### 20.1 Complete Repository Structure
- `data/`: `raw/` (`focus/`, `focus_sample/`, `microsoft_toolkit/`, `aws/`, `azure/`), `processed/` (`aws/`, `azure/`, `uploads/`), `normalized/`, `reference/`, `telemetry/`, `analytics/`, `reports/`
- `data_engineering/`: `ingestion/`, `cleaning/`, `validation/`, `focus_normalization/`
- `analytics/`: `dbt/` (`models/{staging,intermediate,analytics,marts}/`, `tests/`), `duckdb/` (`queries.py`, `run_phase4.py`, `finopsflow.duckdb`), `deployment_impact.py`
- `unit_economics/`: `engine.py`, `run_phase5.py`
- `models/`: `preprocessing/`, `anomaly_detection/`, `forecasting/`, `saved_models/`, `run_phase6.py`
- `recommendations/`: `engine.py`
- `reporting/`: `exporter.py`, `alerts.py`
- `dashboard/`: `app.py`, `theme.py`, `components/charts.py`, `pages_impl/` (8 pages)
- `backend/` & `frontend/`: FastAPI app (`main.py`, `api/routes.py`, `schemas/models.py`, `services/finops_service.py`) + React bundle
- `scripts/`: `run_pipeline.py`, `run_performance_benchmark.py`
- `tests/`: 9 test modules (`44` tests total)
- `docs/`: Technical reports + `docs/project_report/`

### 20.2 Setup, Execution & Testing Commands
```powershell
# 1. Install dependencies
cd C:\Users\DELL\Desktop\FinOpsFlow
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Run complete end-to-end data + dbt + ML pipeline
.\.venv\Scripts\python.exe -m scripts.run_pipeline

# 3. Launch 8-page Streamlit Dashboard (http://localhost:8501)
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py

# 4. Run dbt tests standalone
cd C:\Users\DELL\Desktop\FinOpsFlow\analytics\dbt
..\..\.venv\Scripts\dbt.exe test --profiles-dir .

# 5. Run Pytest suite & scalability benchmark
cd C:\Users\DELL\Desktop\FinOpsFlow
.\.venv\Scripts\python.exe -m pytest tests -v
.\.venv\Scripts\python.exe -m scripts.run_performance_benchmark
```

### 20.3 Key Formulas Summary
- **Waterfall Bridge:** $\text{Net Billed Cost} = \text{Gross Usage} + \text{Purchases \& Tax} + \text{Credits \& Adjustments}$
- **Cost per Attributed Resource:** $\frac{\sum \text{BilledCost (ResourceId IS NOT NULL)}}{\text{COUNT(DISTINCT ResourceId)}}$
- **Cost per Active User:** $\frac{\text{Total Daily Billed Cost}}{\text{Daily Active Users}}$ | **Cost per API Call:** $\frac{\text{Total Daily Billed Cost}}{\text{Total API Calls}}$
- **Cost per Premium User (`usage_based`):** $\frac{\text{Day Cost} \times (\text{Premium API Calls} / \text{Total API Calls})}{\text{Daily Active Premium Users}}$
- **Anomaly Z-Score:** $z = \frac{x - \mu}{\sigma}$ | **IQR Bounds:** $[Q_1 - 1.5\cdot\text{IQR},\ Q_3 + 1.5\cdot\text{IQR}]$
- **Safe MAPE:** $\text{MAPE} = \frac{100}{n}\sum_{i=1}^{n}\left|\frac{y_i - \hat{y}_i}{y_i}\right|$ (only when all $y_i > 10^{-6}$)

### 20.4 Troubleshooting Guide
- **`IOException: No files found that match ../../data/normalized/...` when querying DuckDB views:** Staging views use relative paths from `analytics/dbt/`. Query materialized `BASE TABLE`s (`fact_cloud_cost`, `mart_*`) or run from `analytics/dbt/`.
- **`DuckDB database not found`:** Run `.\.venv\Scripts\python.exe -m scripts.run_pipeline` first to build `analytics/duckdb/finopsflow.duckdb`.
- **Windows Store Python sandbox `Unable to create process`:** Run commands inside the local terminal (outside restricted sandboxes) using `.\.venv\Scripts\python.exe`.
- **Webhook alerts show `skipped_unconfigured`:** Expected behavior when `FINOPSFLOW_WEBHOOK_URL` is unset; use **Run Alert Dry-Run (Test Mode)** or configure the env var.

### 20.5 Glossary of Technical Terms
- **FOCUS 1.0:** FinOps Open Cost and Usage Specification v1.0, an open multi-cloud billing schema standard.
- **`BilledCost` vs `EffectiveCost`:** Invoiced amount due vs amortized cost spreading upfront commitments over usage.
- **Snappy Parquet:** Columnar compressed file format optimized for analytical queries.
- **DuckDB & dbt Core:** Embedded analytical SQL engine paired with SQL model transformation and testing orchestration.
- **Isolation Forest:** Unsupervised tree-based anomaly detection algorithm that isolates outliers in fewer random splits.
- **Sankey / Waterfall Charts:** Flow diagram showing cost movement across stages / bridge chart showing positive and negative drivers from gross to net cost.
