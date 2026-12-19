"""Official FOCUS 1.0 schema definitions and conformance validator.

Targets FOCUS Specification v1.0 (https://focus.finops.org/) aligned with
Microsoft FinOps Toolkit FocusCost_1.0.json metadata and FOCUS-Sample-Data.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd


FOCUS_VERSION = "1.0"

# Core 44 FOCUS 1.0 columns observed in FOCUS-Sample-Data and FocusCost_1.0.json
FOCUS_1_0_REQUIRED_COLUMNS: tuple[str, ...] = (
    "BilledCost",
    "BillingAccountId",
    "BillingCurrency",
    "BillingPeriodEnd",
    "BillingPeriodStart",
    "ChargeCategory",
    "ChargePeriodEnd",
    "ChargePeriodStart",
    "EffectiveCost",
    "InvoiceIssuerName",
    "ProviderName",
    "PublisherName",
    "ServiceCategory",
    "ServiceName",
)

FOCUS_1_0_CORE_COLUMNS: tuple[str, ...] = (
    "AvailabilityZone",
    "BilledCost",
    "BillingAccountId",
    "BillingAccountName",
    "BillingCurrency",
    "BillingPeriodEnd",
    "BillingPeriodStart",
    "ChargeCategory",
    "ChargeClass",
    "ChargeDescription",
    "ChargeFrequency",
    "ChargePeriodEnd",
    "ChargePeriodStart",
    "CommitmentDiscountCategory",
    "CommitmentDiscountId",
    "CommitmentDiscountName",
    "CommitmentDiscountStatus",
    "CommitmentDiscountType",
    "ConsumedQuantity",
    "ConsumedUnit",
    "ContractedCost",
    "ContractedUnitPrice",
    "EffectiveCost",
    "Id",
    "InvoiceIssuerName",
    "ListCost",
    "ListUnitPrice",
    "PricingCategory",
    "PricingQuantity",
    "PricingUnit",
    "ProviderName",
    "PublisherName",
    "RegionId",
    "RegionName",
    "ResourceId",
    "ResourceName",
    "ResourceType",
    "ServiceCategory",
    "ServiceName",
    "SkuId",
    "SkuPriceId",
    "SubAccountId",
    "SubAccountName",
    "Tags",
)

FOCUS_DATETIME_COLUMNS: tuple[str, ...] = (
    "BillingPeriodStart",
    "BillingPeriodEnd",
    "ChargePeriodStart",
    "ChargePeriodEnd",
)

FOCUS_NUMERIC_COLUMNS: tuple[str, ...] = (
    "BilledCost",
    "ContractedCost",
    "ContractedUnitPrice",
    "EffectiveCost",
    "ListCost",
    "ListUnitPrice",
    "ConsumedQuantity",
    "PricingQuantity",
)

ALLOWED_CHARGE_CATEGORIES = {"Usage", "Purchase", "Credit", "Adjustment", "Tax"}
ALLOWED_PRICING_CATEGORIES = {"Standard", "Committed", "Dynamic", "Other"}


@dataclass
class FocusValidationReport:
    """Structured FOCUS 1.0 schema validation and conformance summary."""

    dataset_key: str
    focus_version: str
    row_count: int
    column_count: int
    missing_required_columns: List[str] = field(default_factory=list)
    non_null_violations: Dict[str, int] = field(default_factory=dict)
    invalid_charge_categories: Dict[str, int] = field(default_factory=dict)
    invalid_pricing_categories: Dict[str, int] = field(default_factory=dict)
    period_order_violations: int = 0
    zero_effective_nonzero_billed_rows: int = 0
    negative_billed_usage_rows: int = 0
    flagged_invalid_row_count: int = 0
    is_structurally_valid: bool = True
    conformance_notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def load_focus_metadata_columns(metadata_path: Path) -> List[str]:
    """Load official column names from FocusCost_1.0.json if available."""
    if not metadata_path.exists():
        return list(FOCUS_1_0_CORE_COLUMNS)
    payload = json.loads(metadata_path.read_text(encoding="utf-8"))
    return [col["ColumnName"] for col in payload.get("Columns", []) if "ColumnName" in col]


def validate_focus_dataframe(
    df: pd.DataFrame, dataset_key: str
) -> tuple[FocusValidationReport, pd.DataFrame]:
    """Validate a DataFrame against FOCUS 1.0 rules and return flagged invalid rows.

    Does NOT drop invalid/anomalous financial rows; instead returns a flagged
    subset DataFrame so financial totals remain intact and auditable.
    """
    missing_required = [c for c in FOCUS_1_0_REQUIRED_COLUMNS if c not in df.columns]

    non_null_checks = (
        "BilledCost",
        "EffectiveCost",
        "BillingAccountId",
        "BillingCurrency",
        "BillingPeriodStart",
        "BillingPeriodEnd",
        "ChargeCategory",
        "ChargePeriodStart",
        "ChargePeriodEnd",
        "ProviderName",
        "ServiceName",
    )
    non_null_violations: Dict[str, int] = {}
    for col in non_null_checks:
        if col in df.columns:
            null_cnt = int(df[col].isna().sum())
            if null_cnt > 0:
                non_null_violations[col] = null_cnt

    invalid_charge: Dict[str, int] = {}
    if "ChargeCategory" in df.columns:
        bad_cc = df["ChargeCategory"].dropna()
        bad_cc = bad_cc[~bad_cc.isin(ALLOWED_CHARGE_CATEGORIES)]
        if not bad_cc.empty:
            invalid_charge = {str(k): int(v) for k, v in bad_cc.value_counts().items()}

    invalid_pricing: Dict[str, int] = {}
    if "PricingCategory" in df.columns:
        bad_pc = df["PricingCategory"].dropna()
        bad_pc = bad_pc[~bad_pc.isin(ALLOWED_PRICING_CATEGORIES)]
        if not bad_pc.empty:
            invalid_pricing = {str(k): int(v) for k, v in bad_pc.value_counts().items()}

    period_violations = 0
    if {"ChargePeriodStart", "ChargePeriodEnd"}.issubset(df.columns):
        s = pd.to_datetime(df["ChargePeriodStart"], errors="coerce")
        e = pd.to_datetime(df["ChargePeriodEnd"], errors="coerce")
        period_violations = int((e < s).fillna(False).sum())

    zero_eff_nonzero_billed = 0
    negative_billed_usage = 0
    if {"EffectiveCost", "BilledCost"}.issubset(df.columns):
        eff = pd.to_numeric(df["EffectiveCost"], errors="coerce")
        bil = pd.to_numeric(df["BilledCost"], errors="coerce")
        zero_eff_nonzero_billed = int(((eff == 0) & (bil != 0)).fillna(False).sum())
        if "ChargeCategory" in df.columns:
            negative_billed_usage = int(
                ((bil < 0) & (df["ChargeCategory"] == "Usage")).fillna(False).sum()
            )

    # Flag rows with schema/completeness issues for the invalid-record report
    issue_reasons = pd.Series("", index=df.index, dtype="object")
    if "BillingCurrency" in df.columns:
        mask = df["BillingCurrency"].isna()
        issue_reasons = issue_reasons.where(~mask, issue_reasons + "MISSING_BILLING_CURRENCY;")
    if "ChargeCategory" in df.columns:
        mask = df["ChargeCategory"].isna() | (~df["ChargeCategory"].isin(ALLOWED_CHARGE_CATEGORIES))
        issue_reasons = issue_reasons.where(~mask, issue_reasons + "INVALID_CHARGE_CATEGORY;")
    if "PricingCategory" in df.columns:
        mask = df["PricingCategory"].notna() & (~df["PricingCategory"].isin(ALLOWED_PRICING_CATEGORIES))
        issue_reasons = issue_reasons.where(~mask, issue_reasons + "INVALID_PRICING_CATEGORY;")
    if {"BilledCost", "ChargeCategory"}.issubset(df.columns):
        bil = pd.to_numeric(df["BilledCost"], errors="coerce")
        mask = (bil < 0) & (df["ChargeCategory"] == "Usage")
        issue_reasons = issue_reasons.where(~mask, issue_reasons + "NEGATIVE_USAGE_BILLED_COST;")

    flagged_mask = issue_reasons != ""
    flagged_df = df.loc[flagged_mask].copy()
    if not flagged_df.empty:
        flagged_df["validation_issue_reason"] = issue_reasons.loc[flagged_mask].str.rstrip(";")

    notes: List[str] = [
        f"Validated against FOCUS {FOCUS_VERSION} core column and domain constraints.",
        "Partial conformance check: validates core required columns, timestamps, numeric costs, and enum domains; full FinOps Certified FOCUS conformance requires provider-specific commitment/tax audit.",
    ]
    if zero_eff_nonzero_billed > 0:
        notes.append(
            f"{zero_eff_nonzero_billed:,} rows have EffectiveCost == 0 while BilledCost != 0; preserved without altering source values."
        )
    if negative_billed_usage > 0:
        notes.append(
            f"{negative_billed_usage:,} rows have ChargeCategory == 'Usage' with negative BilledCost (billing corrections/re-rating); preserved for financial reconciliation."
        )

    is_structurally_valid = len(missing_required) == 0 and period_violations == 0

    report = FocusValidationReport(
        dataset_key=dataset_key,
        focus_version=FOCUS_VERSION,
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        missing_required_columns=missing_required,
        non_null_violations=non_null_violations,
        invalid_charge_categories=invalid_charge,
        invalid_pricing_categories=invalid_pricing,
        period_order_violations=period_violations,
        zero_effective_nonzero_billed_rows=zero_eff_nonzero_billed,
        negative_billed_usage_rows=negative_billed_usage,
        flagged_invalid_row_count=int(len(flagged_df)),
        is_structurally_valid=is_structurally_valid,
        conformance_notes=notes,
    )
    return report, flagged_df
