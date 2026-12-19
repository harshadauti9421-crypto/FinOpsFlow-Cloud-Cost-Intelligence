"""Phase 4 runner: execute dbt models + dbt tests and benchmark DuckDB analytical queries."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict

from analytics.duckdb.queries import (
    DUCKDB_PATH,
    get_overview_metrics,
    query_by_business_unit,
    query_by_charge_category,
    query_by_environment,
    query_by_provider,
    query_by_region,
    query_by_resource,
    query_by_service,
    query_daily_spend,
    query_monthly_spend,
    query_weekly_spend,
)
from data_engineering.ingestion.dataset_registry import REPORTS_DIR


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DBT_DIR = PROJECT_ROOT / "analytics" / "dbt"


def _find_dbt_executable() -> str:
    """Locate the dbt CLI executable cross-platform (Windows .exe or Linux/macOS binary)."""
    bin_dir = Path(sys.executable).parent
    for candidate in ("dbt.exe", "dbt"):
        p = bin_dir / candidate
        if p.exists():
            return str(p)
    return "dbt"


def run_dbt_pipeline(dbt_dir: Path = DBT_DIR, run_tests: bool = True) -> Dict[str, Any]:
    """Run `dbt run` (and optionally `dbt test`) using the project's dbt executable."""
    dbt_exe = _find_dbt_executable()

    t0 = time.perf_counter()
    run_proc = subprocess.run(
        [dbt_exe, "run", "--profiles-dir", str(dbt_dir)],
        cwd=str(dbt_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    run_sec = round(time.perf_counter() - t0, 3)

    if run_proc.returncode != 0:
        raise RuntimeError(f"dbt run failed:\n{run_proc.stdout}\n{run_proc.stderr}")

    test_sec = 0.0
    test_stdout = ""
    if run_tests:
        t1 = time.perf_counter()
        test_proc = subprocess.run(
            [dbt_exe, "test", "--profiles-dir", str(dbt_dir)],
            cwd=str(dbt_dir),
            capture_output=True,
            text=True,
            check=False,
        )
        test_sec = round(time.perf_counter() - t1, 3)
        if test_proc.returncode != 0:
            raise RuntimeError(f"dbt test failed:\n{test_proc.stdout}\n{test_proc.stderr}")
        test_stdout = test_proc.stdout.strip()

    return {
        "dbt_run_seconds": run_sec,
        "dbt_test_seconds": test_sec,
        "dbt_run_stdout": run_proc.stdout.strip(),
        "dbt_test_stdout": test_stdout,
    }


def ensure_duckdb_initialized(db_path: Path = DUCKDB_PATH, dbt_dir: Path = DBT_DIR) -> bool:
    """Build DuckDB warehouse via dbt if missing (e.g., on fresh cloud deployment)."""
    if db_path.exists() and db_path.stat().st_size > 0:
        return False
    db_path.parent.mkdir(parents=True, exist_ok=True)
    run_dbt_pipeline(dbt_dir=dbt_dir, run_tests=False)
    return True


def run_sql_benchmarks(db_path: Path = DUCKDB_PATH) -> Dict[str, Any]:
    """Measure real execution times of DuckDB analytical queries across both scopes."""
    benchmarks: Dict[str, Any] = {}
    for scope_key in ("focus_sample_100k", "azure_ea_demo"):
        overview = get_overview_metrics(scope_key, db_path=db_path)
        providers = query_by_provider(scope_key, db_path=db_path)
        services = query_by_service(scope_key, limit=10, db_path=db_path)
        resources = query_by_resource(scope_key, limit=10, db_path=db_path)
        daily = query_daily_spend(scope_key, db_path=db_path)
        weekly = query_weekly_spend(scope_key, db_path=db_path)
        monthly = query_monthly_spend(scope_key, db_path=db_path)
        regions = query_by_region(scope_key, limit=10, db_path=db_path)
        business_units = query_by_business_unit(scope_key, limit=10, db_path=db_path)
        environments = query_by_environment(scope_key, limit=10, db_path=db_path)
        charge_cats = query_by_charge_category(scope_key, db_path=db_path)

        benchmarks[scope_key] = {
            "overview": overview,
            "query_latencies_ms": {
                "overview": overview["query_time_ms"],
                "provider": providers["query_time_ms"],
                "service": services["query_time_ms"],
                "resource": resources["query_time_ms"],
                "daily": daily["query_time_ms"],
                "weekly": weekly["query_time_ms"],
                "monthly": monthly["query_time_ms"],
                "region": regions["query_time_ms"],
                "business_unit": business_units["query_time_ms"],
                "environment": environments["query_time_ms"],
                "charge_category": charge_cats["query_time_ms"],
            },
            "top_providers": providers["rows"],
            "top_services": services["rows"][:5],
            "monthly_summary": monthly["rows"],
            "environments": environments["rows"][:5],
        }
    return benchmarks


def run_phase4_pipeline(reports_dir: Path = REPORTS_DIR) -> Dict[str, Any]:
    """Execute dbt build + SQL benchmark report."""
    dbt_res = run_dbt_pipeline()
    benchmarks = run_sql_benchmarks()
    report = {
        "duckdb_path": str(DUCKDB_PATH),
        "duckdb_size_bytes": DUCKDB_PATH.stat().st_size if DUCKDB_PATH.exists() else 0,
        "dbt": {
            "dbt_run_seconds": dbt_res["dbt_run_seconds"],
            "dbt_test_seconds": dbt_res["dbt_test_seconds"],
        },
        "benchmarks": benchmarks,
    }
    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "phase4_sql_benchmark.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    return report


if __name__ == "__main__":
    res = run_phase4_pipeline()
    print(
        f"Phase 4 Complete | DuckDB={res['duckdb_size_bytes']:,} bytes | "
        f"dbt run={res['dbt']['dbt_run_seconds']}s | dbt test={res['dbt']['dbt_test_seconds']}s"
    )
    for k, b in res["benchmarks"].items():
        print(f"  [{k}] overview={b['overview']}")
        print(f"    latencies(ms)={b['query_latencies_ms']}")
