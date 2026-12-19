"""End-to-end pipeline runner integrating all four FinOpsFlow team modules.

Execution order:
1. Member 1 (Phase 2 & 3): Ingestion, Data Quality, FOCUS 1.0 Normalization -> Parquet
2. Member 2 (Phase 4 & 5): dbt-duckdb build & tests, SQL Benchmarks, Unit Economics
3. Member 3 (Phase 6): Isolation Forest, Linear Regression, FinOps Recommendations
"""

from __future__ import annotations

import time

from analytics.duckdb.run_phase4 import run_phase4_pipeline
from data_engineering.focus_normalization.run_phase3 import run_phase3_pipeline
from data_engineering.validation.run_phase2 import run_phase2_pipeline
from models.run_phase6 import run_phase6_pipeline
from unit_economics.run_phase5 import run_phase5_pipeline


def main() -> None:
    t0 = time.perf_counter()
    print("[1/5] Running Phase 2: Ingestion & Data Quality Validation...")
    run_phase2_pipeline()

    print("[2/5] Running Phase 3: FOCUS 1.0 Normalization & Parquet Generation...")
    run_phase3_pipeline()

    print("[3/5] Running Phase 4: dbt-duckdb Models, Tests & SQL Benchmarks...")
    run_phase4_pipeline()

    print("[4/5] Running Phase 5: Transparent Unit Economics Engine...")
    run_phase5_pipeline()

    print("[5/5] Running Phase 6: Isolation Forest, Linear Regression & Recommendations...")
    run_phase6_pipeline()

    elapsed = round(time.perf_counter() - t0, 2)
    print(f"FinOpsFlow full pipeline completed cleanly in {elapsed}s.")


if __name__ == "__main__":
    main()
