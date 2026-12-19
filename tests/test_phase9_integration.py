"""Phase 9 Pytest suite: end-to-end cross-module integration verification."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import app
from data_engineering.ingestion.dataset_registry import REPORTS_DIR


client = TestClient(app)


def test_cross_module_consistency_across_all_layers() -> None:
    """Verify Parquet normalization -> DuckDB/dbt -> Unit Econ -> ML -> FastAPI agree."""
    norm_summary = json.loads(
        (REPORTS_DIR / "phase3_normalization_summary.json").read_text(encoding="utf-8")
    )
    sql_bench = json.loads(
        (REPORTS_DIR / "phase4_sql_benchmark.json").read_text(encoding="utf-8")
    )
    ue_report = json.loads(
        (REPORTS_DIR / "phase5_unit_economics.json").read_text(encoding="utf-8")
    )
    ml_report = json.loads(
        (REPORTS_DIR / "phase6_ml_and_recommendations.json").read_text(encoding="utf-8")
    )

    for dataset_key in ("focus_sample_100k", "azure_ea_demo"):
        # 1. Normalization row & cost totals match DuckDB overview API
        norm_ds = norm_summary["datasets"][dataset_key]
        api_ov = client.get("/api/analytics/overview", params={"dataset": dataset_key}).json()["overview"]
        assert api_ov["total_line_items"] == norm_ds["row_count"]

        expected_billed = (
            norm_ds["cost_reconciliation"].get("billed_cost_sum")
            or norm_ds["cost_reconciliation"].get("mapped_billed_cost_sum")
        )
        assert api_ov["total_billed_cost"] == expected_billed
        assert api_ov["total_billed_cost"] == sql_bench["benchmarks"][dataset_key]["overview"]["total_billed_cost"]

        # 2. Unit economics API matches Phase 5 report
        api_ue = client.get("/api/analytics/unit-economics", params={"dataset": dataset_key}).json()
        assert len(api_ue["metrics"]) == len(ue_report[dataset_key]["metrics"])

        # 3. ML Anomaly, Forecast & Recommendation APIs match Phase 6 outputs
        api_anom = client.get("/api/anomalies", params={"dataset": dataset_key}).json()
        assert api_anom["anomaly_count"] == ml_report[dataset_key]["anomaly_detection"]["anomaly_count"]

        api_fc = client.get("/api/forecast", params={"dataset": dataset_key}).json()
        assert api_fc["thirty_day_forecast"]["status"] == "unsupported"

        api_rec = client.get("/api/recommendations", params={"dataset": dataset_key}).json()
        assert api_rec["recommendation_count"] == ml_report[dataset_key]["recommendations"]["recommendation_count"]


def test_frontend_production_bundle_exists() -> None:
    """Confirm React production bundle was built successfully."""
    dist_index = Path("c:/Users/DELL/Desktop/FinOpsFlow/frontend/dist/index.html")
    assert dist_index.exists()
    assert dist_index.stat().st_size > 0
