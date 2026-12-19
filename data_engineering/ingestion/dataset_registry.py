"""Registry of approved real-world secondary datasets and reference tables.

Strict provenance and organization-separation rules:
- Every dataset preserves its original publisher, official URL, license, and
  data classification (anonymized sample, EA demo export, or reference lookup).
- Unrelated datasets (e.g., FOCUS Sample Data vs. Microsoft EA Demo) belong to
  distinct organizations and periods and MUST NEVER be merged as one company.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List


PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"
NORMALIZED_DATA_DIR = PROJECT_ROOT / "data" / "normalized"
REPORTS_DIR = PROJECT_ROOT / "data" / "reports"


@dataclass(frozen=True)
class DatasetSourceSpec:
    """Immutable provenance and schema classification for an approved dataset."""

    key: str
    display_name: str
    relative_path: str
    publisher: str
    source_url: str
    license_name: str
    classification: str  # anonymized_real_world_sample | ea_demo_account_sample | supplementary_reference_data
    input_kind: str  # standardized_focus_1_0 | native_azure_ea_actual | native_azure_ea_amortized | reference_lookup
    organization_scope: str
    focus_version: str | None
    primary_key_columns: tuple[str, ...]
    date_columns: tuple[str, ...]
    cost_columns: tuple[str, ...]
    usage_columns: tuple[str, ...]
    notes: str

    def resolve_path(self, raw_dir: Path = RAW_DATA_DIR) -> Path:
        """Return the absolute path under the raw data directory."""
        return (raw_dir / self.relative_path).resolve()


DATASET_REGISTRY: Dict[str, DatasetSourceSpec] = {
    "focus_sample_100k": DatasetSourceSpec(
        key="focus_sample_100k",
        display_name="FinOps Foundation FOCUS 1.0 Sample (100,000 rows)",
        relative_path="focus_sample/focus_sample_100000.csv.gz",
        publisher="FinOps Foundation (FOCUS Working Group)",
        source_url="https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data",
        license_name="CC BY 4.0",
        classification="anonymized_real_world_sample",
        input_kind="standardized_focus_1_0",
        organization_scope="focus_sandbox_multi_cloud_anonymized",
        focus_version="1.0",
        primary_key_columns=("Id",),
        date_columns=(
            "BillingPeriodStart",
            "BillingPeriodEnd",
            "ChargePeriodStart",
            "ChargePeriodEnd",
        ),
        cost_columns=("BilledCost", "EffectiveCost", "ListCost", "ContractedCost"),
        usage_columns=("ConsumedQuantity", "PricingQuantity"),
        notes=(
            "Anonymized multi-cloud FOCUS 1.0 sample covering AWS, Microsoft, Oracle, "
            "and Google Cloud (sparse: 2 rows). Already standardized to FOCUS 1.0."
        ),
    ),
    "azure_ea_actual": DatasetSourceSpec(
        key="azure_ea_actual",
        display_name="Microsoft FinOps Toolkit EA Cost Actual (Demo Account)",
        relative_path="microsoft_toolkit/examples/EA-Cost-Actual.csv",
        publisher="Microsoft Corporation (FinOps Toolkit v15)",
        source_url="https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data",
        license_name="MIT",
        classification="ea_demo_account_sample",
        input_kind="native_azure_ea_actual",
        organization_scope="microsoft_ea_demo_account",
        focus_version=None,
        primary_key_columns=(),
        date_columns=("Date", "BillingPeriodStartDate", "BillingPeriodEndDate"),
        cost_columns=("CostInBillingCurrency", "EffectivePrice", "UnitPrice", "PayGPrice"),
        usage_columns=("Quantity",),
        notes=(
            "Native Microsoft Cost Management Enterprise Agreement (EA) actual cost export "
            "from an EA demo account. Not production customer billing."
        ),
    ),
    "azure_ea_amortized": DatasetSourceSpec(
        key="azure_ea_amortized",
        display_name="Microsoft FinOps Toolkit EA Cost Amortized (Demo Account)",
        relative_path="microsoft_toolkit/examples/EA-Cost-Amortized.csv",
        publisher="Microsoft Corporation (FinOps Toolkit v15)",
        source_url="https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data",
        license_name="MIT",
        classification="ea_demo_account_sample",
        input_kind="native_azure_ea_amortized",
        organization_scope="microsoft_ea_demo_account",
        focus_version=None,
        primary_key_columns=(),
        date_columns=("Date", "BillingPeriodStartDate", "BillingPeriodEndDate"),
        cost_columns=("CostInBillingCurrency", "EffectivePrice", "UnitPrice", "PayGPrice"),
        usage_columns=("Quantity",),
        notes=(
            "Native Microsoft Cost Management EA amortized cost export from an EA demo account. "
            "Includes amortized reservation/commitment costs."
        ),
    ),
    "azure_ea_focus_1_0": DatasetSourceSpec(
        key="azure_ea_focus_1_0",
        display_name="Microsoft FinOps Toolkit EA Cost FOCUS 1.0 (Demo Account)",
        relative_path="microsoft_toolkit/examples/EA-Cost-FOCUS_1.0.csv",
        publisher="Microsoft Corporation (FinOps Toolkit v15)",
        source_url="https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data",
        license_name="MIT",
        classification="ea_demo_account_sample",
        input_kind="standardized_focus_1_0",
        organization_scope="microsoft_ea_demo_account",
        focus_version="1.0",
        primary_key_columns=(),
        date_columns=(
            "BillingPeriodStart",
            "BillingPeriodEnd",
            "ChargePeriodStart",
            "ChargePeriodEnd",
        ),
        cost_columns=(
            "BilledCost",
            "EffectiveCost",
            "ListCost",
            "ContractedCost",
            "x_BilledCostInUsd",
            "x_EffectiveCostInUsd",
        ),
        usage_columns=("ConsumedQuantity", "PricingQuantity"),
        notes=(
            "Pre-standardized Azure FOCUS 1.0 demo export with 52 x_* Azure extensions. "
            "Used to benchmark native Azure EA -> FOCUS 1.0 mappings."
        ),
    ),
    "ref_pricing_units": DatasetSourceSpec(
        key="ref_pricing_units",
        display_name="Microsoft FinOps Toolkit PricingUnits Reference",
        relative_path="microsoft_toolkit/reference/PricingUnits.csv",
        publisher="Microsoft Corporation (FinOps Toolkit v15)",
        source_url="https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data",
        license_name="MIT",
        classification="supplementary_reference_data",
        input_kind="reference_lookup",
        organization_scope="reference_metadata",
        focus_version=None,
        primary_key_columns=("UnitOfMeasure", "AccountTypes"),
        date_columns=(),
        cost_columns=(),
        usage_columns=("PricingBlockSize",),
        notes="Maps Azure UnitOfMeasure strings to PricingBlockSize and DistinctUnits.",
    ),
    "ref_regions": DatasetSourceSpec(
        key="ref_regions",
        display_name="Microsoft FinOps Toolkit Regions Reference",
        relative_path="microsoft_toolkit/reference/Regions.csv",
        publisher="Microsoft Corporation (FinOps Toolkit v15)",
        source_url="https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data",
        license_name="MIT",
        classification="supplementary_reference_data",
        input_kind="reference_lookup",
        organization_scope="reference_metadata",
        focus_version=None,
        primary_key_columns=("OriginalValue",),
        date_columns=(),
        cost_columns=(),
        usage_columns=(),
        notes="Maps raw Azure ResourceLocation variants to canonical RegionId and RegionName.",
    ),
    "ref_services": DatasetSourceSpec(
        key="ref_services",
        display_name="Microsoft FinOps Toolkit Services Reference",
        relative_path="microsoft_toolkit/reference/Services.csv",
        publisher="Microsoft Corporation (FinOps Toolkit v15)",
        source_url="https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data",
        license_name="MIT",
        classification="supplementary_reference_data",
        input_kind="reference_lookup",
        organization_scope="reference_metadata",
        focus_version=None,
        primary_key_columns=("ConsumedService", "ResourceType"),
        date_columns=(),
        cost_columns=(),
        usage_columns=(),
        notes="Maps Azure ConsumedService and ResourceType to FOCUS ServiceName and ServiceCategory.",
    ),
    "ref_resource_types": DatasetSourceSpec(
        key="ref_resource_types",
        display_name="Microsoft FinOps Toolkit ResourceTypes Reference",
        relative_path="microsoft_toolkit/reference/ResourceTypes.csv",
        publisher="Microsoft Corporation (FinOps Toolkit v15)",
        source_url="https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data",
        license_name="MIT",
        classification="supplementary_reference_data",
        input_kind="reference_lookup",
        organization_scope="reference_metadata",
        focus_version=None,
        primary_key_columns=("ResourceType",),
        date_columns=(),
        cost_columns=(),
        usage_columns=(),
        notes="Maps Azure ResourceType codes to human-readable Singular/PluralDisplayName.",
    ),
    "ref_commitment_eligibility": DatasetSourceSpec(
        key="ref_commitment_eligibility",
        display_name="Microsoft FinOps Toolkit CommitmentDiscountEligibility Reference",
        relative_path="microsoft_toolkit/reference/CommitmentDiscountEligibility.csv",
        publisher="Microsoft Corporation (FinOps Toolkit v15)",
        source_url="https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data",
        license_name="MIT",
        classification="supplementary_reference_data",
        input_kind="reference_lookup",
        organization_scope="reference_metadata",
        focus_version=None,
        primary_key_columns=("MeterId",),
        date_columns=(),
        cost_columns=(),
        usage_columns=(),
        notes="Maps Azure MeterId values to Reservation/Savings Plan spend and usage eligibility.",
    ),
    "ref_instance_size_flexibility": DatasetSourceSpec(
        key="ref_instance_size_flexibility",
        display_name="Microsoft FinOps Toolkit InstanceSizeFlexibility Reference",
        relative_path="microsoft_toolkit/reference/InstanceSizeFlexibility.csv",
        publisher="Microsoft Corporation (FinOps Toolkit v15)",
        source_url="https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data",
        license_name="MIT",
        classification="supplementary_reference_data",
        input_kind="reference_lookup",
        organization_scope="reference_metadata",
        focus_version=None,
        primary_key_columns=("ArmSkuName",),
        date_columns=(),
        cost_columns=(),
        usage_columns=(),
        notes="Maps Azure ARM SKU names to InstanceSizeFlexibilityGroup and normalization Ratio.",
    ),
}


def get_dataset_spec(key: str) -> DatasetSourceSpec:
    """Retrieve a registered DatasetSourceSpec by key."""
    if key not in DATASET_REGISTRY:
        available = ", ".join(sorted(DATASET_REGISTRY.keys()))
        raise KeyError(f"Unknown dataset key '{key}'. Available keys: {available}")
    return DATASET_REGISTRY[key]


def list_dataset_specs() -> List[DatasetSourceSpec]:
    """Return all registered dataset specifications."""
    return list(DATASET_REGISTRY.values())
