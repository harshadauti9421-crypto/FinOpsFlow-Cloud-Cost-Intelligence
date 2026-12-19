# FinOpsFlow — Scalability & Performance Benchmark

Measured on genuine FinOps Foundation FOCUS 1.0 records (no synthetic row duplication).

| Scale | Rows | Ingestion (s) | Cleaning + Snappy Parquet (s) | DuckDB Query (s) | Total (s) | Peak Traced Memory (MB) | Parquet Size (MB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 100k | 100,000 | 3.7748 | 3.0219 | 0.0456 | 6.8423 | 135.92 | 6.13 |
| 500k | 500,000 | 14.7628 | 15.1983 | 0.1437 | 30.1048 | 635.68 | 32.1 |
| 1m | 1,000,000 | 24.4202 | 21.6567 | 0.0741 | 46.151 | 1264.61 | 66.25 |