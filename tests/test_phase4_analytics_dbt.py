"""Phase 4 Pytest suite: dbt-duckdb pipeline, analytical queries, and financial consistency."""

from __future__ import annotations

import pytest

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
    resolve_scope,
)
from analytics.duckdb.run_phase4 import run_phase4_pipeline


@pytest.fixture(scope="module")
def phase4_outputs() -> dict:
    """Ensure dbt models & tests pass and return SQL benchmark metrics."""
    return run_phase4_pipeline()


def test_dbt_run_and_tests_succeed(phase4_outputs: dict) -> None:
    """Verify dbt created DuckDB tables and all dbt schema/singular tests passed."""
    assert DUCKDB_PATH.exists()
    assert phase4_outputs["duckdb_size_bytes"] > 0
    assert phase4_outputs["dbt"]["dbt_run_seconds"] > 0
    assert phase4_outputs["dbt"]["dbt_test_seconds"] > 0


def test_overview_metrics_match_reconciled_totals(phase4_outputs: dict) -> None:
    """Analytical overview must exactly match Phase 3 Parquet financial totals per scope."""
    focus_ov = get_overview_metrics("focus_sample_100k")
    assert focus_ov["total_line_items"] == 100_000
    assert focus_ov["total_billed_cost"] == 1426.9224
    assert focus_ov["total_effective_cost"] == 914.6
    assert focus_ov["provider_count"] == 4
    assert focus_ov["distinct_days"] == 31

    az_ov = get_overview_metrics("azure_ea_demo")
    assert az_ov["total_line_items"] == 135_272
    assert az_ov["total_billed_cost"] == 35445.859
    assert az_ov["total_effective_cost"] == 36040.5961
    assert az_ov["provider_count"] == 1
    assert az_ov["distinct_days"] == 19


def test_analytical_dimensions_and_filters(phase4_outputs: dict) -> None:
    """Verify provider, service, resource, daily, monthly, region, BU, and environment queries."""
    prov = query_by_provider("focus_sample_100k")
    assert len(prov["rows"]) == 4

    svc = query_by_service("focus_sample_100k", limit=5)
    assert len(svc["rows"]) == 5

    res = query_by_resource("focus_sample_100k", limit=5)
    assert len(res["rows"]) == 5
    assert all(r["has_resource_id"] for r in res["rows"])

    daily_all = query_daily_spend("focus_sample_100k", contiguous_only=False)
    daily_contig = query_daily_spend("focus_sample_100k", contiguous_only=True)
    assert len(daily_all["rows"]) == 31
    assert len(daily_contig["rows"]) == 30  # Excludes isolated 2024-03-21 Google Cloud day

    monthly = query_monthly_spend("focus_sample_100k")
    assert len(monthly["rows"]) >= 2

    regions = query_by_region("focus_sample_100k", limit=5)
    assert len(regions["rows"]) == 5

    envs = query_by_environment("focus_sample_100k", limit=10)
    assert any(r["environment"] == "Untagged" for r in envs["rows"])

    bus = query_by_business_unit("focus_sample_100k", limit=10)
    assert len(bus["rows"]) == 10
    bus_all = query_by_business_unit("focus_sample_100k", limit=2000)
    assert any(r["business_unit"] == "Untagged" for r in bus_all["rows"])

    cats = query_by_charge_category("focus_sample_100k")
    assert {r["charge_category"] for r in cats["rows"]} == {
        "Usage",
        "Credit",
        "Adjustment",
        "Tax",
        "Purchase",
    }


def test_resolve_scope_rejects_unknown_dataset() -> None:
    """Invalid dataset keys must fail loudly instead of silently mixing scopes."""
    with pytest.raises(ValueError, match="Unsupported dataset scope"):
        resolve_scope("non_existent_scope")
