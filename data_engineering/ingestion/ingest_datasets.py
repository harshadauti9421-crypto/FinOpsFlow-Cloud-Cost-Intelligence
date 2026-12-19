"""Dataset-specific ingestion functions for FOCUS, native Azure EA, and reference CSVs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pandas as pd

from data_engineering.ingestion.base_ingestor import LoadedSourceFile, read_csv_safely
from data_engineering.ingestion.dataset_registry import (
    RAW_DATA_DIR,
    DatasetSourceSpec,
    get_dataset_spec,
)


@dataclass
class IngestionResult:
    """Combined provenance specification and loaded source payload."""

    spec: DatasetSourceSpec
    loaded: LoadedSourceFile

    @property
    def df(self) -> pd.DataFrame:
        return self.loaded.dataframe


# Keep identifier columns as strings during CSV load so leading zeros are never lost.
FOCUS_STRING_DTYPES = {
    "BillingAccountId": "string",
    "BillingAccountName": "string",
    "BillingCurrency": "string",
    "CommitmentDiscountId": "string",
    "Id": "string",
    "ProviderName": "string",
    "PublisherName": "string",
    "RegionId": "string",
    "ResourceId": "string",
    "ServiceName": "string",
    "ServiceCategory": "string",
    "SkuId": "string",
    "SkuPriceId": "string",
    "SubAccountId": "string",
    "Tags": "string",
}

AZURE_EA_STRING_DTYPES = {
    "SubscriptionId": "string",
    "MeterId": "string",
    "ResourceId": "string",
    "ReservationId": "string",
    "BillingAccountId": "string",
    "BillingProfileId": "string",
    "InvoiceSectionId": "string",
    "PartNumber": "string",
    "Tags": "string",
    "benefitId": "string",
}


def ingest_focus_sample(
    file_path: Optional[Path] = None,
    raw_dir: Path = RAW_DATA_DIR,
    nrows: Optional[int] = None,
    spec_key: str = "focus_sample_100k",
) -> IngestionResult:
    """Ingest an already-standardized FOCUS 1.0 CSV or CSV.GZ dataset."""
    spec = get_dataset_spec(spec_key)
    target = file_path if file_path is not None else spec.resolve_path(raw_dir)
    loaded = read_csv_safely(
        target,
        allowed_root=raw_dir if file_path is None else None,
        dtype_overrides=FOCUS_STRING_DTYPES,
        nrows=nrows,
    )
    return IngestionResult(spec=spec, loaded=loaded)


def ingest_azure_ea_billing(
    dataset_key: str = "azure_ea_actual",
    file_path: Optional[Path] = None,
    raw_dir: Path = RAW_DATA_DIR,
    nrows: Optional[int] = None,
) -> IngestionResult:
    """Ingest a native Microsoft Cost Management EA export (Actual or Amortized)."""
    if dataset_key not in {"azure_ea_actual", "azure_ea_amortized"}:
        raise ValueError(
            "dataset_key for native Azure EA ingestion must be "
            "'azure_ea_actual' or 'azure_ea_amortized'."
        )
    spec = get_dataset_spec(dataset_key)
    target = file_path if file_path is not None else spec.resolve_path(raw_dir)
    loaded = read_csv_safely(
        target,
        allowed_root=raw_dir if file_path is None else None,
        dtype_overrides=AZURE_EA_STRING_DTYPES,
        nrows=nrows,
    )
    return IngestionResult(spec=spec, loaded=loaded)


def ingest_reference_table(
    dataset_key: str,
    file_path: Optional[Path] = None,
    raw_dir: Path = RAW_DATA_DIR,
) -> IngestionResult:
    """Ingest a Microsoft FinOps Toolkit open-data reference CSV."""
    spec = get_dataset_spec(dataset_key)
    if spec.input_kind != "reference_lookup":
        raise ValueError(f"Dataset '{dataset_key}' is not a reference_lookup table.")
    target = file_path if file_path is None else file_path
    loaded = read_csv_safely(
        target if file_path is not None else spec.resolve_path(raw_dir),
        allowed_root=raw_dir if file_path is None else None,
    )
    return IngestionResult(spec=spec, loaded=loaded)


def ingest_dataset_by_key(
    dataset_key: str,
    raw_dir: Path = RAW_DATA_DIR,
    nrows: Optional[int] = None,
) -> IngestionResult:
    """Dispatch ingestion to the appropriate dataset-specific reader."""
    spec = get_dataset_spec(dataset_key)
    if spec.input_kind == "standardized_focus_1_0":
        return ingest_focus_sample(raw_dir=raw_dir, nrows=nrows, spec_key=dataset_key)
    if spec.input_kind in {"native_azure_ea_actual", "native_azure_ea_amortized"}:
        return ingest_azure_ea_billing(dataset_key=dataset_key, raw_dir=raw_dir, nrows=nrows)
    if spec.input_kind == "reference_lookup":
        return ingest_reference_table(dataset_key=dataset_key, raw_dir=raw_dir)
    raise ValueError(f"Unsupported input_kind '{spec.input_kind}' for '{dataset_key}'.")
