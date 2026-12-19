"""Measure actual ingestion, cleaning, Parquet export, and DuckDB aggregation
performance at 100K, 500K, and 1M genuine rows.
"""

from __future__ import annotations

import json
import tempfile
import time
import tracemalloc
from pathlib import Path
from typing import Any, Dict, List

import duckdb
import pandas as pd

from data_engineering.cleaning.cleaner import clean_billing_dataframe
from data_engineering.ingestion.dataset_registry import PROJECT_ROOT, RAW_DATA_DIR, REPORTS_DIR


def _benchmark_slice(source_gz: Path, nrows: int, label: str) -> Dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        tracemalloc.start()
        t_ing_0 = time.perf_counter()
        df = pd.read_csv(source_gz, compression="gzip", nrows=nrows, low_memory=False)
        ing_sec = round(time.perf_counter() - t_ing_0, 4)

        t_clean_0 = time.perf_counter()
        cleaned, _, report = clean_billing_dataframe(
            df,
            dataset_key=f"bench_{label}",
            processed_dir=tmp_dir,
            reports_dir=None,
        )
        clean_sec = round(time.perf_counter() - t_clean_0, 4)
        parquet_path = Path(report.cleaned_parquet_path)

        t_sql_0 = time.perf_counter()
        con = duckdb.connect(":memory:")
        agg = con.execute(
            """
            SELECT ProviderName, COUNT(*), ROUND(SUM(BilledCost), 4)
            FROM read_parquet(?)
            GROUP BY 1
            ORDER BY 3 DESC
            """,
            [str(parquet_path)],
        ).fetchall()
        con.close()
        sql_sec = round(time.perf_counter() - t_sql_0, 4)

        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        return {
            "scale_label": label,
            "source_file": source_gz.name,
            "rows_processed": int(len(cleaned)),
            "columns": int(len(cleaned.columns)),
            "ingestion_seconds": ing_sec,
            "cleaning_and_parquet_seconds": clean_sec,
            "duckdb_parquet_query_seconds": sql_sec,
            "total_pipeline_seconds": round(ing_sec + clean_sec + sql_sec, 4),
            "peak_traced_memory_mb": round(peak_bytes / (1024 * 1024), 2),
            "parquet_size_mb": round(parquet_path.stat().st_size / (1024 * 1024), 2),
            "provider_count_in_slice": len(agg),
        }


def run_benchmarks() -> List[Dict[str, Any]]:
    src_100k = RAW_DATA_DIR / "focus_sample" / "focus_sample_100000.csv.gz"
    src_1m = RAW_DATA_DIR / "focus" / "focus_sample_1m_real.csv.gz"
    results: List[Dict[str, Any]] = []

    if src_100k.exists():
        results.append(_benchmark_slice(src_100k, 100_000, "100k"))
    if src_1m.exists():
        results.append(_benchmark_slice(src_1m, 500_000, "500k"))
        results.append(_benchmark_slice(src_1m, 1_000_000, "1m"))

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_json = REPORTS_DIR / "performance_benchmark.json"
    out_json.write_text(json.dumps({"benchmarks": results}, indent=2), encoding="utf-8")

    md_lines = [
        "# FinOpsFlow — Scalability & Performance Benchmark",
        "",
        "Measured on genuine FinOps Foundation FOCUS 1.0 records (no synthetic row duplication).",
        "",
        "| Scale | Rows | Ingestion (s) | Cleaning + Snappy Parquet (s) | DuckDB Query (s) | Total (s) | Peak Traced Memory (MB) | Parquet Size (MB) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        md_lines.append(
            f"| {r['scale_label']} | {r['rows_processed']:,} | {r['ingestion_seconds']} | "
            f"{r['cleaning_and_parquet_seconds']} | {r['duckdb_parquet_query_seconds']} | "
            f"{r['total_pipeline_seconds']} | {r['peak_traced_memory_mb']} | {r['parquet_size_mb']} |"
        )
    docs_dir = PROJECT_ROOT / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    (docs_dir / "performance_benchmark.md").write_text("\n".join(md_lines), encoding="utf-8")
    return results


if __name__ == "__main__":
    res = run_benchmarks()
    print(json.dumps(res, indent=2))
