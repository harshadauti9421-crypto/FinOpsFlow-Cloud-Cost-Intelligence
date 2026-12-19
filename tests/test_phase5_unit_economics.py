"""Phase 5 Pytest suite: transparent Unit Economics formulas, guards, and outputs."""

from __future__ import annotations

import pytest

from unit_economics.engine import (
    _safe_divide,
    compute_unit_economics_summary,
    query_daily_unit_trends,
    query_unit_breakdown,
)


def test_zero_denominator_guard() -> None:
    """Zero or near-zero denominators must return None rather than raising ZeroDivisionError."""
    assert _safe_divide(100.0, 0.0) is None
    assert _safe_divide(100.0, 1e-15) is None
    assert _safe_divide(100.0, 4.0) == pytest.approx(25.0)


def test_focus_sample_unit_economics_and_no_double_counting() -> None:
    """Verify supported metrics, exact reconciliation, and unavailable user metrics."""
    summary = compute_unit_economics_summary("focus_sample_100k")
    metrics = {m["metric_id"]: m for m in summary["metrics"]}

    res = metrics["cost_per_resource"]
    assert res["status"] == "available"
    bd = res["calculation_breakdown"]
    assert bd["distinct_attributed_resources"] == 44_603
    assert bd["attributed_billed_cost"] + bd["unattributed_billed_cost"] == pytest.approx(
        1426.9224, abs=0.01
    )

    gb_m = metrics["cost_per_gb_month"]
    assert gb_m["status"] == "available"
    assert gb_m["value"] > 0

    vcpu = metrics["cost_per_vcpu_hour"]
    assert vcpu["status"] == "available"
    assert vcpu["calculation_breakdown"]["positive_qty_rows"] > 0

    req_1k = metrics["cost_per_1k_requests"]
    assert req_1k["status"] == "partial"
    assert req_1k["value"] > 0

    growth = metrics["cloud_cost_growth"]
    assert growth["status"] == "available"
    assert isinstance(growth["value"], float)

    assert metrics["cost_per_active_user"]["status"] == "unavailable"
    assert metrics["cost_per_active_user"]["value"] is None
    assert metrics["cost_per_premium_user"]["status"] == "unavailable"
    assert metrics["cost_per_premium_user"]["value"] is None


def test_azure_ea_unit_economics_labels_missing_units_unavailable() -> None:
    """Azure EA lacks vCPU-Hours and Requests units; engine must label them unavailable."""
    summary = compute_unit_economics_summary("azure_ea_demo")
    metrics = {m["metric_id"]: m for m in summary["metrics"]}

    assert metrics["cost_per_resource"]["status"] == "available"
    assert metrics["cost_per_gb_month"]["status"] == "available"
    assert metrics["cloud_cost_growth"]["status"] == "available"

    assert metrics["cost_per_vcpu_hour"]["status"] == "unavailable"
    assert metrics["cost_per_1k_requests"]["status"] == "unavailable"
    assert metrics["cost_per_active_user"]["status"] == "unavailable"


def test_unit_breakdown_and_daily_trends() -> None:
    """Unit breakdown must group strictly by matching consumed_unit with positive quantities."""
    breakdown = query_unit_breakdown("focus_sample_100k", limit=10)
    assert len(breakdown) == 10
    assert all(row["total_positive_quantity"] > 0 for row in breakdown)

    gb_trends = query_daily_unit_trends("focus_sample_100k", unit_group="gb_month")
    assert len(gb_trends) >= 20
    assert all(row["billed_cost_per_unit"] >= 0 for row in gb_trends)
