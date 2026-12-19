"""Phase 7 Pytest suite: FastAPI endpoints, upload safety, Swagger, and path sanitization."""

from __future__ import annotations

import gzip
import json

from fastapi.testclient import TestClient

from backend.main import app
from data_engineering.ingestion.dataset_registry import RAW_DATA_DIR


client = TestClient(app)


def test_health_datasets_and_swagger() -> None:
    """Verify health, dataset provenance list, and Swagger OpenAPI docs."""
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["duckdb_ready"] is True

    r_ds = client.get("/api/datasets")
    assert r_ds.status_code == 200
    datasets = r_ds.json()
    assert len(datasets) == 2
    assert datasets[0]["dataset_scope"] != datasets[1]["dataset_scope"]

    r_docs = client.get("/docs")
    assert r_docs.status_code == 200


def test_analytics_overview_cloud_spend_and_unit_economics() -> None:
    """Verify analytics and unit economics endpoints return exact reconciled numbers."""
    r_ov = client.get("/api/analytics/overview", params={"dataset": "focus_sample_100k"})
    assert r_ov.status_code == 200
    ov = r_ov.json()["overview"]
    assert ov["total_billed_cost"] == 1426.9224
    assert ov["total_line_items"] == 100_000

    # Filtered by provider=AWS
    r_aws = client.get(
        "/api/analytics/overview",
        params={"dataset": "focus_sample_100k", "provider": "AWS"},
    )
    assert r_aws.status_code == 200
    assert r_aws.json()["overview"]["total_billed_cost"] == 833.6123

    r_spend = client.get("/api/analytics/cloud-spend", params={"dataset": "azure_ea_demo", "limit": 5})
    assert r_spend.status_code == 200
    assert len(r_spend.json()["by_service"]) == 5

    r_ue = client.get("/api/analytics/unit-economics", params={"dataset": "focus_sample_100k"})
    assert r_ue.status_code == 200
    metrics = {m["metric_id"]: m for m in r_ue.json()["metrics"]}
    assert metrics["cost_per_active_user"]["status"] == "unavailable"

    # Invalid dataset key must return 400
    r_bad = client.get("/api/analytics/overview", params={"dataset": "fake_company"})
    assert r_bad.status_code == 400


def test_ml_recommendations_data_quality_and_no_host_path_leak() -> None:
    """Verify ML, recommendations, FOCUS standardization, and absence of host OS paths."""
    endpoints = [
        "/api/anomalies?dataset=focus_sample_100k",
        "/api/forecast?dataset=focus_sample_100k",
        "/api/recommendations?dataset=focus_sample_100k",
        "/api/data-quality",
        "/api/focus/standardization?dataset=azure_ea_demo",
    ]
    for url in endpoints:
        resp = client.get(url)
        assert resp.status_code == 200, f"Failed on {url}: {resp.text}"
        serialized = json.dumps(resp.json())
        assert "C:\\Users\\" not in serialized
        assert "C:/Users/" not in serialized


def test_upload_and_normalize_real_slice_plus_security_rejections() -> None:
    """Verify upload validation on a real 20-row slice and rejection of unsafe files."""
    # Reject invalid extension
    r_exe = client.post(
        "/api/upload/billing",
        files={"file": ("payload.py", b"print('unsafe')", "text/plain")},
    )
    assert r_exe.status_code == 400

    # Reject empty upload
    r_empty = client.post(
        "/api/upload/billing",
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert r_empty.status_code == 400

    # Reject invalid upload_id on normalize
    r_bad_id = client.post("/api/process/normalize", json={"upload_id": "../etc/passwd"})
    assert r_bad_id.status_code == 400

    # Upload genuine 20-row slice from downloaded focus_sample_100000.csv.gz
    gz_path = RAW_DATA_DIR / "focus_sample" / "focus_sample_100000.csv.gz"
    with gzip.open(gz_path, "rt", encoding="utf-8") as handle:
        lines = [handle.readline() for _ in range(21)]
    csv_bytes = "".join(lines).encode("utf-8")

    r_up = client.post(
        "/api/upload/billing",
        files={"file": ("../../traversal_ignored_slice.csv", csv_bytes, "text/csv")},
    )
    assert r_up.status_code == 200
    up_data = r_up.json()
    assert up_data["detected_format"] == "focus_sample_100k"
    assert up_data["row_count"] == 20
    assert up_data["is_valid"] is True
    assert up_data["original_filename"] == "traversal_ignored_slice.csv"

    r_norm = client.post("/api/process/normalize", json={"upload_id": up_data["upload_id"]})
    assert r_norm.status_code == 200
    norm_data = r_norm.json()
    assert norm_data["status"] == "normalized"
    assert norm_data["row_count"] == 20
    assert norm_data["is_structurally_valid"] is True
