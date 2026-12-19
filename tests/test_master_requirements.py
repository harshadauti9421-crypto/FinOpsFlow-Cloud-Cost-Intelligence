"""Comprehensive tests covering dataset docs, cleaning, Parquet ingestion,
AWS/FOCUS mapping, currency conversion, allocation reconciliation, deployment impact,
exports (CSV/XLSX), and Streamlit dashboard rendering.
"""

from __future__ import annotations

import io
from pathlib import Path

import openpyxl
import pandas as pd
import pytest

from analytics.deployment_impact import analyze_deployment_impact, list_deployment_events
from data_engineering.cleaning.cleaner import clean_billing_dataframe
from data_engineering.focus_normalization.normalizer import normalize_aws_cur_to_focus
from data_engineering.ingestion.base_ingestor import (
    check_duplicate_ingestion,
    read_parquet_safely,
    record_ingestion_event,
)
from data_engineering.ingestion.dataset_registry import PROJECT_ROOT, RAW_DATA_DIR
from models.anomaly_detection.detector import detect_service_level_anomalies
from reporting.exporter import export_report_bytes
from unit_economics.engine import (
    compute_telemetry_unit_economics,
    query_cost_allocation_summary,
)
from utils.currency import convert_usd_amount, format_currency


def test_documentation_and_telemetry_artifacts_exist() -> None:
    """Verify mandatory dataset inspection, source docs, manifest, and demo telemetry exist."""
    assert (PROJECT_ROOT / "docs" / "dataset_inspection_report.md").exists()
    assert (PROJECT_ROOT / "docs" / "data_sources.md").exists()
    assert (RAW_DATA_DIR / "download_manifest.json").exists()
    tel_path = PROJECT_ROOT / "data" / "telemetry" / "demo_user_activity_telemetry.csv"
    dep_path = PROJECT_ROOT / "data" / "telemetry" / "demo_deployment_events.csv"
    assert tel_path.exists() and dep_path.exists()
    tel_df = pd.read_csv(tel_path)
    assert bool(tel_df["is_demonstration_data"].all()) is True


def test_parquet_ingestion_and_duplicate_ledger(tmp_path: Path) -> None:
    """Verify Parquet ingestion and SHA-256 duplicate-ingestion ledger detection."""
    pq_path = tmp_path / "sample.parquet"
    pd.DataFrame({"a": [1, 2], "b": ["x", "y"]}).to_parquet(pq_path, index=False)
    loaded = read_parquet_safely(pq_path, allowed_root=tmp_path)
    assert len(loaded.dataframe) == 2
    assert loaded.compression == "parquet"

    ledger = tmp_path / "ledger.jsonl"
    assert check_duplicate_ingestion(loaded.sha256, "test_ds", ledger_path=ledger) is False
    record_ingestion_event(loaded, "test_ds", ledger_path=ledger)
    assert check_duplicate_ingestion(loaded.sha256, "test_ds", ledger_path=ledger) is True


def test_cleaner_preserves_negative_credits_and_flags_bad_rows(tmp_path: Path) -> None:
    """Cleaner must preserve negative credits/refunds and flag corrupt rows without silent drops."""
    df = pd.DataFrame(
        {
            "ChargePeriodStart": ["2024-09-01", "2024-09-02", "bad-date"],
            "BilledCost": [100.0, -25.5, 10.0],
            "BillingCurrency": ["usd", "USD", None],
            "ResourceId": ["res-1", None, "res-3"],
            "ChargeCategory": ["Usage", "Credit", "Usage"],
        }
    )
    cleaned, flagged, rep = clean_billing_dataframe(
        df, dataset_key="unit_test", processed_dir=tmp_path, reports_dir=tmp_path
    )
    assert len(cleaned) == 3
    assert rep.preserved_negative_cost_rows == 1
    assert float(cleaned["BilledCost"].sum()) == pytest.approx(84.5)
    assert len(flagged) == 1
    assert "UNPARSEABLE_DATE" in str(flagged.iloc[0]["dq_cleaning_reason"])
    assert "MISSING_CURRENCY" in str(flagged.iloc[0]["dq_cleaning_reason"])
    assert Path(rep.cleaned_parquet_path).exists()


def test_aws_cur_end_to_end_focus_normalization(tmp_path: Path) -> None:
    """AWS CUR normalization must write valid FOCUS 1.0 Parquet and report unmapped optional fields."""
    cur_df = pd.DataFrame(
        {
            "identity/LineItemId": ["li-1", "li-2", "li-3"],
            "bill/PayerAccountId": ["111122223333"] * 3,
            "bill/BillingPeriodStartDate": ["2024-09-01T00:00:00Z"] * 3,
            "bill/BillingPeriodEndDate": ["2024-10-01T00:00:00Z"] * 3,
            "lineItem/UsageStartDate": ["2024-09-01T00:00:00Z", "2024-09-02T00:00:00Z", "2024-09-03T00:00:00Z"],
            "lineItem/UsageEndDate": ["2024-09-01T01:00:00Z", "2024-09-02T01:00:00Z", "2024-09-03T01:00:00Z"],
            "lineItem/LineItemType": ["Usage", "Credit", "Refund"],
            "lineItem/UnblendedCost": [45.0, -10.0, -5.0],
            "lineItem/CurrencyCode": ["USD", "USD", "USD"],
            "lineItem/UsageAmount": [10.0, 0.0, 0.0],
            "pricing/unit": ["Hrs", "None", "None"],
            "lineItem/ProductCode": ["AmazonEC2", "AmazonEC2", "AmazonS3"],
            "product/productFamily": ["Compute", "Compute", "Storage"],
            "product/regionCode": ["us-east-1", "us-east-1", "us-east-1"],
            "lineItem/ResourceId": ["i-123", None, None],
        }
    )
    out = normalize_aws_cur_to_focus(
        cur_df, dataset_key="aws_test", normalized_dir=tmp_path, reports_dir=tmp_path
    )
    assert out.row_count == 3
    assert out.validation_report.is_structurally_valid is True
    assert out.mapping_report["cost_reconciliation"]["billed_cost_sum"] == 30.0
    assert len(out.mapping_report["unmapped_optional_focus_columns"]) > 0


def test_telemetry_unit_economics_and_allocation_reconciliation() -> None:
    """Cost per Premium User & Cost Allocation must reconcile 100% with the cost pool."""
    for method in ("usage_based", "direct", "equal"):
        res = compute_telemetry_unit_economics("focus_sample_100k", allocation_method=method)
        assert res["telemetry_is_demonstration"] is True
        assert res["reconciliation"]["is_reconciled"] is True
        assert res["kpis"]["cost_per_premium_user"] is not None
        assert res["kpis"]["cost_per_active_user"] is not None
        assert res["kpis"]["cost_per_api_call"] is not None

    alloc = query_cost_allocation_summary("focus_sample_100k")
    assert alloc["reconciliation"]["is_reconciled"] is True
    alloc_az = query_cost_allocation_summary("azure_ea_demo")
    assert alloc_az["reconciliation"]["is_reconciled"] is True


def test_currency_conversion_and_deployment_impact() -> None:
    """Verify FX conversion math and deployment impact observed-association disclosure."""
    assert convert_usd_amount(10.0, "USD") == 10.0
    assert convert_usd_amount(10.0, "INR") == pytest.approx(845.0)
    assert format_currency(10.0, "INR") == "₹845.00"

    events = list_deployment_events("focus_sample_100k")
    assert len(events) >= 1
    impact = analyze_deployment_impact("focus_sample_100k", deployment_date=events[0]["deployment_date"], window_days=5)
    assert impact["status"] == "completed"
    assert "observed temporal association" in impact["causal_caveat"].lower()
    assert impact["percentage_changes"]["avg_daily_billed_cost_pct"] is not None


def test_service_level_anomalies_and_csv_excel_exports() -> None:
    """Verify service-level anomaly detection and valid CSV/Excel exports."""
    svc_anoms = detect_service_level_anomalies("focus_sample_100k")
    assert len(svc_anoms) >= 1
    assert "Observed" not in svc_anoms[0]["status"] or "Investigation" in svc_anoms[0]["status"]

    for exp_type in ("daily_cost", "monthly_cost", "unit_economics", "cost_allocation", "anomalies", "data_quality"):
        csv_b, _, csv_name = export_report_bytes(exp_type, fmt="csv", dataset="focus_sample_100k")
        assert len(csv_b) > 20 and csv_name.endswith(".csv")
        xlsx_b, _, xlsx_name = export_report_bytes(exp_type, fmt="xlsx", dataset="focus_sample_100k")
        assert xlsx_name.endswith(".xlsx")
        wb = openpyxl.load_workbook(io.BytesIO(xlsx_b))
        assert wb.active.max_row >= 2


def test_streamlit_app_renders_without_error() -> None:
    """Smoke-test all 7 Streamlit dashboard pages using Streamlit AppTest."""
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(PROJECT_ROOT / "dashboard" / "app.py"), default_timeout=30)
    at.run()
    assert not at.exception
    assert len(at.metric) >= 5

    for page_name in (
        "Cloud Cost Analysis",
        "Unit Economics",
        "Anomaly Detection",
        "Deployment Impact",
        "Cost Allocation",
        "FOCUS Data Quality",
        "Data Management",
    ):
        at.sidebar.radio[1].set_value(page_name).run()
        assert not at.exception, f"Streamlit exception on page '{page_name}': {at.exception}"


def test_provider_separation_and_raw_aws_cur_demo_audit() -> None:
    """Verify AWS/Azure processed Parquet separation and raw AWS CUR demo fixture audit."""
    import json
    from data_engineering.ingestion.dataset_registry import PROCESSED_DATA_DIR, REPORTS_DIR

    aws_pq = PROCESSED_DATA_DIR / "aws" / "aws_focus_cleaned.parquet"
    az_pq = PROCESSED_DATA_DIR / "azure" / "azure_focus_cleaned.parquet"
    assert aws_pq.exists() and az_pq.exists()

    fa = json.loads((REPORTS_DIR / "provider_filter_audit.json").read_text(encoding="utf-8"))
    assert fa["total_rows_before_filter"] == 100_000
    assert fa["aws_rows"] == 94_351
    assert fa["azure_rows"] == 4_964
    assert fa["mvp_filtered_rows_total"] == 99_315
    assert fa["excluded_rows_total"] == 685

    na = json.loads((REPORTS_DIR / "normalization_audit.json").read_text(encoding="utf-8"))
    aws_demo = na["raw_format_normalization_demonstrations"]["aws_cur_demo_fixture"]
    assert aws_demo["status"] == "demonstration_normalized"
    assert aws_demo["is_demonstration_fixture"] is True
    assert aws_demo["cost_reconciliation"]["billed_cost_diff"] == 0.0
    assert "aws_custom_legacy_tag" in aws_demo["unsupported_source_columns"]


def test_weekly_spend_charge_category_and_mvp_filter() -> None:
    """Verify weekly aggregation, charge_category filtering, and AWS+Azure MVP filter."""
    from analytics.duckdb.queries import query_filtered_spend_summary, query_weekly_spend

    weekly = query_weekly_spend("focus_sample_100k")
    assert len(weekly["rows"]) >= 4

    mvp = query_filtered_spend_summary("focus_sample_100k", mvp_aws_azure_only=True)
    assert mvp["overview"]["total_line_items"] == 99_315
    assert {r["provider_name"] for r in mvp["by_provider"]} == {"AWS", "Microsoft"}

    cred = query_filtered_spend_summary("focus_sample_100k", charge_category="Credit")
    assert cred["overview"]["total_billed_cost"] < 0


def test_40pct_deployment_demo_and_resource_anomalies() -> None:
    """Verify +40% cost-per-customer demo scenario and resource/provider anomaly detectors."""
    from analytics.deployment_impact import build_40pct_cost_per_customer_demo_scenario
    from models.anomaly_detection.detector import (
        detect_provider_level_anomalies,
        detect_resource_level_anomalies,
    )

    demo40 = build_40pct_cost_per_customer_demo_scenario("focus_sample_100k")
    assert demo40["is_demonstration_scenario"] is True
    assert demo40["percentage_changes"]["avg_cost_per_active_user_pct"] == 40.0
    assert demo40["percentage_changes"]["avg_cost_per_premium_user_pct"] == 40.0

    res_anoms = detect_resource_level_anomalies("focus_sample_100k")
    assert len(res_anoms) >= 1
    assert res_anoms[0]["detection_method"] == "Statistical_ZScore_Resource"

    prov_anoms = detect_provider_level_anomalies("focus_sample_100k")
    assert len(prov_anoms) >= 1


def test_sankey_waterfall_and_webhook_alerts(tmp_path: Path) -> None:
    """Verify Sankey/Waterfall reconciliation and optional webhook alerts (test mode, dedup, failure)."""
    from dashboard.components.charts import (
        build_cost_allocation_sankey,
        build_cost_waterfall_figure,
    )
    from reporting.alerts import dispatch_anomaly_alerts

    sankey_fig, sankey_meta = build_cost_allocation_sankey("focus_sample_100k")
    assert len(sankey_fig.data) == 1
    assert sankey_meta["node_count"] >= 5 and sankey_meta["link_count"] >= 4

    wf_fig, wf_recon = build_cost_waterfall_figure(
        gross_usage_usd=2000.0,
        purchase_and_tax_usd=200.0,
        credits_and_adjustments_usd=-773.0776,
        net_billed_usd=1426.9224,
    )
    assert len(wf_fig.data) == 1
    assert wf_recon["is_reconciled"] is True

    log_path = tmp_path / "alerts.jsonl"
    sample_anoms = [
        {
            "charge_date": "2024-09-27",
            "is_anomaly": True,
            "affected_provider": "AWS",
            "affected_service": "AmazonEC2",
            "affected_resource": "i-test",
            "actual_expenditure": 129.42,
            "expected_baseline": 55.0,
            "anomaly_score": 0.65,
            "detection_method": "IsolationForest",
        }
    ]

    # 1. Test mode works cleanly without webhook URL
    dry = dispatch_anomaly_alerts(
        "focus_sandbox_multi_cloud_anonymized",
        sample_anoms,
        webhook_url="",
        test_mode=True,
        log_path=log_path,
    )
    assert dry["dry_run_count"] == 1
    assert dry["failed_count"] == 0

    # 2. Unconfigured live mode skips gracefully without raising
    unconf = dispatch_anomaly_alerts(
        "focus_sandbox_multi_cloud_anonymized",
        sample_anoms,
        webhook_url="",
        test_mode=False,
        log_path=log_path,
    )
    assert unconf["skipped_unconfigured_count"] == 1

    # 3. Invalid local URL fails gracefully and logs status
    fail = dispatch_anomaly_alerts(
        "focus_sandbox_multi_cloud_anonymized",
        sample_anoms,
        webhook_url="http://127.0.0.1:59999/nonexistent",
        test_mode=False,
        log_path=log_path,
        timeout_seconds=0.5,
    )
    assert fail["failed_count"] == 1
    assert log_path.exists()
