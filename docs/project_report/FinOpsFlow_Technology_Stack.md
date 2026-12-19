# FinOpsFlow — Technology Stack Rationale & Alternatives

Verified directly from `requirements.txt` and repository source modules.

| Technology | Version Constraint (`requirements.txt`) | Role in FinOpsFlow | Where Used | Why Selected Over Alternatives |
|---|---|---|---|---|
| **Python** | 3.12 (`.venv` running `3.12.10`) | Core orchestration, ETL, ML, API, and UI runtime | Entire codebase | Unified ecosystem across Arrow/DuckDB, scikit-learn, FastAPI, and Streamlit without JVM/cluster overhead. |
| **Pandas** | `>=2.2,<2.4` | Tabular cleaning, datetime/numeric validation, JSON tag parsing, joins | `data_engineering/`, `models/`, `reporting/` | Rapid schema inspection, `.to_datetime`, `.to_numeric`, and `.groupby` ergonomics on 100K–1M row datasets. |
| **NumPy** | `>=2.0,<2.3` | Vectorized array masks, conditional cost basis mapping, deterministic RNG | `cleaner.py`, `normalizer.py`, `telemetry_generator.py`, `forecaster.py` | Zero-loop vectorized financial arithmetic (`np.where`) and metric calculations (`_safe_mape`). |
| **Apache Arrow / PyArrow** | `>=18.0,<20.0` | Columnar memory bridge and Snappy Parquet I/O | `base_ingestor.py`, `cleaner.py`, `normalizer.py` | Fast columnar serialization (~9.1 MB gzip CSV -> 6.13 MB Snappy Parquet at 100K rows) and direct DuckDB zero-copy scanning. |
| **Parquet (Snappy)** | Format via PyArrow | Analytical storage format for cleaned & standardized billing | `data/processed/`, `data/normalized/`, `data/analytics/` | Columnar compression, typed schema preservation, and predicate/column pushdown for DuckDB. |
| **DuckDB** | `>=1.1,<1.4` | Embedded analytical OLAP SQL engine | `analytics/duckdb/finopsflow.duckdb`, `queries.py`, `unit_economics/engine.py` | Executes complex aggregations in **57–143 ms** in-process without ClickHouse/Spark server setup. |
| **dbt Core (`dbt-duckdb`)** | `>=1.9,<1.10` | Modular SQL transformation DAG, documentation, schema & financial tests | `analytics/dbt/` | Enforces staging/intermediate/mart lineage plus automated `unique`, `not_null`, `accepted_values`, and financial reconciliation tests. |
| **scikit-learn** | `>=1.5,<1.7` | Unsupervised anomaly detection & OLS forecasting | `models/anomaly_detection/detector.py`, `models/forecasting/forecaster.py` | Lightweight, reproducible (`random_state=42`) `StandardScaler + IsolationForest` and `LinearRegression` serialized with `joblib`. |
| **SciPy & Joblib** | `scipy>=1.14,<1.19`, `joblib>=1.4,<1.5` | Scientific math backend & deterministic `.joblib` model persistence | `models/saved_models/*.joblib` | Standard scikit-learn runtime and fast model serialization. |
| **Plotly** | `>=5.24,<7.5` | Interactive charts including Sankey, Waterfall, Time-Series, Bar, Donut | `dashboard/pages_impl/*.py`, `dashboard/components/charts.py` | Native support for `go.Sankey`, `go.Waterfall`, hover tooltips, and light/dark templates. |
| **Streamlit** | `>=1.40,<1.70` | Primary 8-page interactive FinOps analytics web dashboard | `dashboard/app.py`, `dashboard/theme.py` | Rapid Python-native data app framework with built-in AppTest support (`streamlit.testing.v1`). |
| **OpenPyXL** | `>=3.1,<3.2` | Multi-sheet/styled `.xlsx` workbook export | `reporting/exporter.py` | Generates native Excel workbooks in-memory alongside CSV exports. |
| **FastAPI, Pydantic, Uvicorn** | `fastapi>=0.115,<0.116`, `pydantic>=2.10,<2.11` | Optional REST API backend & OpenAPI Swagger docs | `backend/main.py`, `backend/api/routes.py`, `backend/schemas/models.py` | Powers `/api/*` endpoints, upload validation, What-If simulator, and built React frontend (`frontend/dist/`). |
| **httpx** | `>=0.28,<0.29` | Streaming dataset downloads & optional anomaly webhook POSTs | `dataset_downloader.py`, `reporting/alerts.py` | Modern sync/streaming HTTP client with explicit timeouts and clean error handling. |
| **Pytest** | `>=8.3,<9.0` | Automated unit, integration, data quality, financial, and UI testing | `tests/` (44 tests) | Validates ingestion, FOCUS conformance, DuckDB/dbt reconciliation, ML, FastAPI, alerts, and Streamlit rendering. |
