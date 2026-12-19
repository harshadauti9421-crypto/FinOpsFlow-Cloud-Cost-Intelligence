"""Phase 3 Pytest suite: FOCUS 1.0 normalization, validation, and Parquet generation."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import pytest

from data_engineering.focus_normalization.focus_schema import (
    ALLOWED_CHARGE_CATEGORIES,
    validate_focus_dataframe,
)
from data_engineering.focus_normalization.normalizer import (
    map_aws_cur_dataframe,
    normalize_azure_ea_to_focus,
    normalize_focus_sample,
)
from data_engineering.ingestion.dataset_registry import RAW_DATA_DIR


def test_normalize_focus_sample_100k_preserves_financials_and_fixes_casing(
    tmp_path: Path,
) -> None:
    """FOCUS sample normalization must preserve all 100k rows and fix 'usage' casing."""
    norm_dir = tmp_path / "normalized"
    rep_dir = tmp_path / "reports"
    out = normalize_focus_sample(
        raw_dir=RAW_DATA_DIR, normalized_dir=norm_dir, reports_dir=rep_dir
    )

    assert out.row_count == 100_000
    assert out.parquet_path.exists()
    assert out.validation_report.is_structurally_valid is True
    assert out.mapping_report["transformations_recorded"]["charge_category_case_normalized_rows"] == 2

    table = pq.read_table(out.parquet_path)
    assert table.num_rows == 100_000
    df_pq = table.to_pandas()
    assert set(df_pq["ChargeCategory"].dropna().unique()).issubset(ALLOWED_CHARGE_CATEGORIES)
    assert round(float(df_pq["BilledCost"].sum()), 4) == 1426.9224
    assert round(float(df_pq["EffectiveCost"].sum()), 4) == 914.6
    assert "tag_environment" in df_pq.columns
    assert "tag_business_unit" in df_pq.columns


def test_normalize_azure_ea_reconciles_with_official_focus_export(tmp_path: Path) -> None:
    """Native Azure EA Actual + Amortized mapping must reconcile Billed & Effective costs."""
    norm_dir = tmp_path / "normalized"
    rep_dir = tmp_path / "reports"
    out = normalize_azure_ea_to_focus(
        raw_dir=RAW_DATA_DIR,
        normalized_dir=norm_dir,
        reports_dir=rep_dir,
        reconcile_with_official_focus=True,
    )

    assert out.row_count == 135_272
    assert out.parquet_path.exists()
    assert out.validation_report.is_structurally_valid is True

    recon = out.mapping_report["cost_reconciliation"]
    assert recon["mapped_row_count"] == recon["official_microsoft_focus_row_count"]
    assert abs(recon["billed_cost_diff"]) < 0.01
    assert abs(recon["effective_cost_diff"]) < 0.01


def test_aws_cur_mapper_never_blindly_maps_unblended_to_effective_cost() -> None:
    """AWS CUR mapper must not copy UnblendedCost to EffectiveCost on commitment rows without amortization."""
    cur_fixture = pd.DataFrame(
        {
            "identity/LineItemId": ["id-1", "id-2"],
            "bill/PayerAccountId": ["111122223333", "111122223333"],
            "bill/BillingPeriodStartDate": ["2024-09-01T00:00:00Z", "2024-09-01T00:00:00Z"],
            "bill/BillingPeriodEndDate": ["2024-10-01T00:00:00Z", "2024-10-01T00:00:00Z"],
            "lineItem/UsageStartDate": ["2024-09-01T00:00:00Z", "2024-09-01T00:00:00Z"],
            "lineItem/UsageEndDate": ["2024-09-01T01:00:00Z", "2024-09-01T01:00:00Z"],
            "lineItem/LineItemType": ["Usage", "DiscountedUsage"],
            "lineItem/UnblendedCost": [12.50, 0.00],
            "lineItem/CurrencyCode": ["USD", "USD"],
            "lineItem/UsageAmount": [1.0, 1.0],
            "pricing/unit": ["Hrs", "Hrs"],
            "lineItem/ProductCode": ["AmazonEC2", "AmazonEC2"],
            "product/productFamily": ["Compute Instance", "Compute Instance"],
            "product/regionCode": ["us-east-1", "us-east-1"],
            "lineItem/ResourceId": ["i-abc", "i-def"],
        }
    )
    mapped, notes = map_aws_cur_dataframe(cur_fixture)
    assert len(notes) == 1
    assert mapped.loc[0, "BilledCost"] == 12.50
    assert mapped.loc[0, "EffectiveCost"] == 12.50
    # DiscountedUsage without reservation/EffectiveCost must remain NaN, not 0.0 blindly
    assert pd.isna(mapped.loc[1, "EffectiveCost"])


def test_validate_focus_dataframe_detects_period_order_violation() -> None:
    """Validator must flag rows where ChargePeriodEnd precedes ChargePeriodStart."""
    bad_df = pd.DataFrame(
        {
            "BilledCost": [1.0],
            "BillingAccountId": ["acc-1"],
            "BillingCurrency": ["USD"],
            "BillingPeriodStart": ["2024-09-01"],
            "BillingPeriodEnd": ["2024-10-01"],
            "ChargeCategory": ["Usage"],
            "ChargePeriodStart": ["2024-09-10"],
            "ChargePeriodEnd": ["2024-09-09"],  # Invalid inverted period
            "EffectiveCost": [1.0],
            "InvoiceIssuerName": ["AWS"],
            "ProviderName": ["AWS"],
            "PublisherName": ["AWS"],
            "ServiceCategory": ["Compute"],
            "ServiceName": ["AmazonEC2"],
        }
    )
    report, _ = validate_focus_dataframe(bad_df, "bad_test")
    assert report.period_order_violations == 1
    assert report.is_structurally_valid is False
