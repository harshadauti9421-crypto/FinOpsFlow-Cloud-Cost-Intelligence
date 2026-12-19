"""Tests verifying all application improvements: filter consistency, waterfall math,
upload reports, anomaly resource attribution, What-If simulator, and report exports.
"""

from __future__ import annotations

import gzip
import json

from fastapi.testclient import TestClient

from backend.main import app
from data_engineering.ingestion.dataset_registry import RAW_DATA_DIR


client = TestClient(app)


def test_filtered_overview_and_waterfall_bridge_reconcile() -> None:
    """Overview daily_trend must respect filters and Waterfall bridge must sum exactly to Net Billed."""
    for ds in ("focus_sample_100k", "azure_ea_demo"):
        resp = client.get("/api/analytics/overview", params={"dataset": ds})
        assert resp.status_code == 200
        body = resp.json()
        ov = body["overview"]
        daily = body["daily_trend"]
        bridge_sum = sum(
            d["gross_usage_billed_cost"]
            + d["purchase_and_tax_billed_cost"]
            + d["credits_and_adjustments_billed_cost"]
            for d in daily
        )
        assert abs(bridge_sum - ov["total_billed_cost"]) < 0.02

    # Filtered overview (AWS + dev) must match filtered daily_trend sum
    filt = client.get(
        "/api/analytics/overview",
        params={"dataset": "focus_sample_100k", "provider": "AWS", "environment": "dev"},
    ).json()
    daily_sum = sum(d["billed_cost"] for d in filt["daily_trend"])
    assert abs(daily_sum - filt["overview"]["total_billed_cost"]) < 0.02

    # Filtered cloud-spend must respect environment filter
    cs = client.get(
        "/api/analytics/cloud-spend",
        params={"dataset": "focus_sample_100k", "environment": "dev"},
    ).json()
    assert len(cs["by_environment"]) == 1
    assert cs["by_environment"][0]["environment"] == "dev"


def test_upload_validation_report_and_download() -> None:
    """Upload endpoint must return missing values, duplicates, FOCUS checks, and downloadable reports."""
    gz_path = RAW_DATA_DIR / "focus_sample" / "focus_sample_100000.csv.gz"
    with gzip.open(gz_path, "rt", encoding="utf-8") as handle:
        lines = [handle.readline() for _ in range(16)]
    csv_bytes = "".join(lines).encode("utf-8")

    r_up = client.post(
        "/api/upload/billing",
        files={"file": ("audit_slice.csv", csv_bytes, "text/csv")},
    )
    assert r_up.status_code == 200
    up = r_up.json()
    assert up["processing_status"] == "validated"
    assert up["full_row_duplicates"] == 0
    assert up["focus_compatibility"]["is_directly_focus_compatible"] is True
    assert "BilledCost" in up["dtypes"]
    assert "BilledCost" in up["missing_values"]

    r_rep_json = client.get(f"/api/upload/{up['upload_id']}/report", params={"format": "json"})
    assert r_rep_json.status_code == 200
    assert json.loads(r_rep_json.text)["upload_id"] == up["upload_id"]

    r_rep_md = client.get(f"/api/upload/{up['upload_id']}/report", params={"format": "markdown"})
    assert r_rep_md.status_code == 200
    assert "Missing Value Summary" in r_rep_md.text


def test_anomaly_resource_attribution_and_investigations() -> None:
    """Anomalies must include suggested_investigation and affected_resource when available."""
    anom = client.get("/api/anomalies", params={"dataset": "focus_sample_100k"}).json()
    unusual = [r for r in anom["records"] if r["is_anomaly"]]
    assert len(unusual) >= 1
    for rec in unusual:
        assert len(rec["suggested_investigation"]) >= 2
        assert "affected_resource" in rec


def test_what_if_simulator_read_only_math() -> None:
    """What-If simulator must calculate hypothetical reductions accurately without modifying data."""
    opts = client.get("/api/simulator/options", params={"dataset": "focus_sample_100k"}).json()
    assert len(opts["services"]) > 0
    top_svc = opts["services"][0]

    sim = client.post(
        "/api/simulator/what-if",
        json={
            "dataset": "focus_sample_100k",
            "target_type": "service",
            "target_name": top_svc["target_name"],
            "reduction_pct": 25.0,
            "cost_basis": "billed_cost",
        },
    )
    assert sim.status_code == 200
    body = sim.json()
    assert body["is_hypothetical"] is True
    assert abs(body["hypothetical_reduced_expenditure"] - body["original_expenditure"] * 0.75) < 0.01
    assert abs(body["estimated_difference"] - (-body["original_expenditure"] * 0.25)) < 0.01

    # Verify original data untouched
    opts_after = client.get("/api/simulator/options", params={"dataset": "focus_sample_100k"}).json()
    assert opts_after["total_billed_cost"] == opts["total_billed_cost"]


def test_reports_preview_and_exports() -> None:
    """Reports center must export live JSON, Markdown, and CSV reports."""
    prev = client.get("/api/reports/preview", params={"dataset": "azure_ea_demo"})
    assert prev.status_code == 200
    assert prev.json()["expenditure_summary"]["total_billed_cost"] == 35445.859

    for fmt in ("json", "markdown", "csv"):
        exp = client.get("/api/reports/export", params={"dataset": "focus_sample_100k", "format": fmt})
        assert exp.status_code == 200
        assert len(exp.content) > 100
