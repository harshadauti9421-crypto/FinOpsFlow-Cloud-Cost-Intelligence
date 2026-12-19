"""Phase 2 Pytest suite: data ingestion, source validation, and quality profiling."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from data_engineering.ingestion.base_ingestor import (
    LoadedSourceFile,
    compute_sha256,
    validate_safe_source_path,
)
from data_engineering.ingestion.dataset_registry import (
    RAW_DATA_DIR,
    get_dataset_spec,
    list_dataset_specs,
)
from data_engineering.ingestion.ingest_datasets import (
    IngestionResult,
    ingest_azure_ea_billing,
    ingest_focus_sample,
    ingest_reference_table,
)
from data_engineering.validation.file_validator import validate_ingested_dataset
from data_engineering.validation.quality_profiler import (
    build_compatibility_matrix,
    profile_dataset,
)


def test_registry_separates_unrelated_organizations() -> None:
    """FOCUS sample and Microsoft EA demo must remain in separate organization scopes."""
    focus_spec = get_dataset_spec("focus_sample_100k")
    azure_spec = get_dataset_spec("azure_ea_actual")

    assert focus_spec.organization_scope != azure_spec.organization_scope
    assert focus_spec.input_kind == "standardized_focus_1_0"
    assert azure_spec.input_kind == "native_azure_ea_actual"
    assert focus_spec.classification == "anonymized_real_world_sample"
    assert azure_spec.classification == "ea_demo_account_sample"
    assert len(list_dataset_specs()) == 10


def test_safe_source_path_rejects_traversal_and_invalid_extensions(tmp_path: Path) -> None:
    """Reject paths outside allowed_root, empty files, and unsupported extensions."""
    outside = tmp_path.parent / "outside.csv"
    with pytest.raises(ValueError, match="outside allowed root"):
        validate_safe_source_path(outside, allowed_root=tmp_path)

    bad_ext = tmp_path / "script.py"
    bad_ext.write_text("print(1)", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported file format"):
        validate_safe_source_path(bad_ext, allowed_root=tmp_path)

    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        validate_safe_source_path(empty_csv, allowed_root=tmp_path)


def test_ingest_and_validate_focus_sample_100k() -> None:
    """Verify full 100,000-row FOCUS 1.0 sample ingestion, checksum, and quality profile."""
    ingestion = ingest_focus_sample(raw_dir=RAW_DATA_DIR)
    assert len(ingestion.df) == 100_000
    assert len(ingestion.df.columns) == 44
    assert len(ingestion.loaded.sha256) == 64
    assert ingestion.loaded.compression == "gzip"

    # Verify raw file checksum matches a second independent read (source untouched)
    assert compute_sha256(ingestion.loaded.file_path) == ingestion.loaded.sha256

    validation = validate_ingested_dataset(ingestion)
    assert validation.is_valid is True
    assert validation.missing_required_columns == []

    profile = profile_dataset(ingestion, validation)
    assert profile["integrity"]["full_row_duplicates"] == 0
    assert profile["integrity"]["primary_key_duplicates"] == 0
    assert profile["coverage"]["providers"]["AWS"] == 94_351
    assert profile["coverage"]["providers"]["Microsoft"] == 4_964
    assert profile["coverage"]["providers"]["Oracle"] == 683
    assert profile["coverage"]["providers"]["Google Cloud"] == 2
    assert profile["coverage"]["dates"]["ChargePeriodStart"]["distinct_dates"] == 31


def test_ingest_and_validate_azure_ea_actual_and_reference_tables() -> None:
    """Verify native Azure EA Actual export and Microsoft reference CSVs."""
    ea_actual = ingest_azure_ea_billing("azure_ea_actual", raw_dir=RAW_DATA_DIR)
    assert len(ea_actual.df) == 135_253
    assert len(ea_actual.df.columns) == 55

    ea_validation = validate_ingested_dataset(ea_actual)
    assert ea_validation.is_valid is True

    ea_profile = profile_dataset(ea_actual, ea_validation)
    assert ea_profile["coverage"]["dates"]["Date"]["distinct_dates"] == 19
    assert ea_profile["coverage"]["currencies"]["USD"] == 135_253

    pricing_units = ingest_reference_table("ref_pricing_units", raw_dir=RAW_DATA_DIR)
    assert {"UnitOfMeasure", "PricingBlockSize", "DistinctUnits"}.issubset(
        set(pricing_units.df.columns)
    )
    assert len(pricing_units.df) > 0


def test_validator_flags_missing_columns_invalid_dates_and_non_numeric_costs(
    tmp_path: Path,
) -> None:
    """Validation must catch missing columns, invalid dates, non-numeric costs, and duplicate PKs."""
    spec = get_dataset_spec("focus_sample_100k")
    bad_df = pd.DataFrame(
        {
            "Id": ["1", "1"],
            "BilledCost": ["10.50", "not_a_number"],
            "EffectiveCost": [10.0, 5.0],
            "BillingAccountId": ["acc1", "acc1"],
            "BillingCurrency": ["USD", "USD"],
            "BillingPeriodStart": ["2024-09-01", "2024-09-01"],
            "BillingPeriodEnd": ["2024-10-01", "2024-10-01"],
            "ChargeCategory": ["Usage", "Usage"],
            "ChargePeriodStart": ["2024-09-01", "invalid-date"],
            "ChargePeriodEnd": ["2024-09-02", "2024-09-02"],
            "ProviderName": ["AWS", "AWS"],
            # Intentionally omit ServiceName
        }
    )
    dummy_file = tmp_path / "dummy.csv"
    dummy_file.write_text("placeholder", encoding="utf-8")
    loaded = LoadedSourceFile(
        file_path=dummy_file,
        file_size_bytes=11,
        sha256="0" * 64,
        compression=None,
        ingestion_seconds=0.01,
        memory_mb=0.01,
        dataframe=bad_df,
    )
    res = validate_ingested_dataset(IngestionResult(spec=spec, loaded=loaded))
    assert res.is_valid is False
    assert "ServiceName" in res.missing_required_columns
    codes = {issue.code for issue in res.issues}
    assert {"MISSING_REQUIRED_COLUMN", "INVALID_DATE_FORMAT", "NON_NUMERIC_VALUE", "DUPLICATE_PRIMARY_KEY"}.issubset(codes)


def test_compatibility_matrix_marks_user_metrics_unavailable() -> None:
    """Compatibility matrix must honestly mark user-level unit economics as unavailable."""
    focus_ing = ingest_focus_sample(raw_dir=RAW_DATA_DIR, nrows=500)
    ea_ing = ingest_azure_ea_billing("azure_ea_actual", raw_dir=RAW_DATA_DIR, nrows=500)
    focus_prof = profile_dataset(focus_ing, validate_ingested_dataset(focus_ing))
    ea_prof = profile_dataset(ea_ing, validate_ingested_dataset(ea_ing))

    matrix = build_compatibility_matrix(focus_prof, ea_prof)
    by_feature = {row["feature"]: row for row in matrix}
    assert "Unavailable" in by_feature["Cost per Active User / Premium User"]["feasibility"]
    assert by_feature["Daily cloud cost"]["feasibility"] == "Feasible"
