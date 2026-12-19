# FinOpsFlow — Performance & Scalability Report

Source measurements: `data/reports/performance_benchmark.json` and `data/reports/phase4_sql_benchmark.json`.

## 1. Ingestion, Cleaning, Parquet & DuckDB Scaling (Genuine FOCUS 1.0 Records)

Measured on genuine FinOps Foundation FOCUS 1.0 rows (no synthetic row duplication):

| Scale | Rows | Ingestion (s) | Cleaning + Snappy Parquet (s) | DuckDB Parquet Query (s) | Total (s) | Peak Traced Memory (MB) | Parquet Size (MB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 100K | 100,000 | 3.7748 | 3.0219 | 0.0456 | 6.8423 | 135.92 | 6.13 |
| 500K | 500,000 | 14.7628 | 15.1983 | 0.1437 | 30.1048 | 635.68 | 32.10 |
| 1M | 1,000,000 | 24.4202 | 21.6567 | 0.0741 | 46.1510 | 1,264.61 | 66.25 |

> **10M Row Workload Note:** The upstream `FOCUS-Sample-Data` repository does not ship a 10M-row pre-built file locally without downloading the multi-GB Git LFS archive, and FinOpsFlow strictly prohibits duplicating genuine rows to fabricate larger benchmarks. At 1M genuine rows, DuckDB query latency over Snappy Parquet remained **74.1 ms (`0.0741s`)**, well under 1 second.

## 2. End-to-End Pipeline & dbt Build Timings

- **Full Pipeline (`scripts.run_pipeline`):** `98.77s` total (Phase 2 -> Phase 3 -> Phase 4 dbt -> Phase 5 Unit Economics -> Phase 6 ML & Recommendations).
- **dbt Core Build (`dbt run`):** `26.807s`
- **dbt Core Tests (`dbt test`):** `12.424s`
- **DuckDB Database Size (`finopsflow.duckdb`):** `189,018,112` bytes (~`180.26` MB)

## 3. DuckDB Analytical Query Latencies (Measured in Milliseconds)

| Query Endpoint | `focus_sample_100k` (ms) | `azure_ea_demo` (ms) |
|---|---:|---:|
| Overview KPIs | 142.830 | 139.802 |
| By Provider | 96.154 | 57.079 |
| By Service | 124.140 | 65.603 |
| By Resource | 112.317 | 69.348 |
| Daily Spend | 73.868 | 66.114 |
| Weekly Spend | 85.123 | 70.825 |
| Monthly Spend | 102.572 | 72.073 |
| By Region | 101.049 | 70.942 |
| By Business Unit | 76.359 | 71.113 |
| By Environment | 64.624 | 68.624 |
| By Charge Category | 83.716 | 66.339 |

All analytical mart queries execute in **57–143 ms** (sub-second).
