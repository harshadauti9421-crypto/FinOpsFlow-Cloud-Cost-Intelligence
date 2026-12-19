"""Configurable provider-specific FOCUS 1.0 mapping rules and documentation.

Covers three distinct ingestion classes:
1. Already-standardized FOCUS 1.0 datasets (e.g., FOCUS-Sample-Data).
2. Native Microsoft Azure EA Cost Management exports (Actual + Amortized +
   Open Data reference lookups: PricingUnits, Regions, Services, ResourceTypes).
3. AWS Cost and Usage Report (CUR / CUR 2.0) documented schema mapping per
   https://docs.aws.amazon.com/cur/latest/userguide/data-dictionary.html.
   Note: AWS CUR files are not publicly distributed; no fake AWS CUR data is
   generated. The AWS mapper is provided for schema completeness and unit testing.
"""

from __future__ import annotations

from typing import Dict, List


FOCUS_PASSTHROUGH_RULES: List[Dict[str, str]] = [
    {
        "source_column": "*",
        "target_column": "*",
        "rule": "Preserve all 44 native FOCUS 1.0 columns without altering financial values.",
    },
    {
        "source_column": "ChargeCategory",
        "target_column": "ChargeCategory",
        "rule": "Normalize casing (e.g., 'usage' -> 'Usage') while logging raw vs canonical counts.",
    },
    {
        "source_column": "BillingPeriodStart, BillingPeriodEnd, ChargePeriodStart, ChargePeriodEnd",
        "target_column": "datetime64[ns]",
        "rule": "Parse ISO timestamps cleanly to Arrow-compatible datetime64[ns].",
    },
    {
        "source_column": "BilledCost, EffectiveCost, ListCost, ContractedCost, ConsumedQuantity, PricingQuantity",
        "target_column": "float64",
        "rule": "Cast numeric cost and quantity columns to float64 without inventing missing values.",
    },
    {
        "source_column": "Tags",
        "target_column": "tag_application, tag_environment, tag_business_unit, tag_cost_center",
        "rule": "Extract common JSON tag keys into nullable helper columns; keep raw Tags intact.",
    },
]

AZURE_EA_MAPPING_RULES: List[Dict[str, str]] = [
    {
        "source_column": "CostInBillingCurrency (EA-Cost-Actual.csv)",
        "target_column": "BilledCost",
        "rule": "Actual invoiced cost; 0.0 for Amortized-only UnusedSavingsPlan rows.",
    },
    {
        "source_column": "CostInBillingCurrency (EA-Cost-Amortized.csv)",
        "target_column": "EffectiveCost",
        "rule": "Amortized cost including reservation/savings-plan amortization; 0.0 for Actual-only Purchase rows.",
    },
    {
        "source_column": "PayGPrice * Quantity",
        "target_column": "ListCost",
        "rule": "Public list cost derived from PayGPrice and PricingQuantity when available (0.0 for Purchase/Unused rows without list rate).",
    },
    {
        "source_column": "UnitPrice * Quantity",
        "target_column": "ContractedCost",
        "rule": "Contracted EA cost derived from UnitPrice and PricingQuantity.",
    },
    {
        "source_column": "Quantity, UnitOfMeasure + PricingUnits.csv",
        "target_column": "PricingQuantity, PricingUnit, ConsumedQuantity, ConsumedUnit",
        "rule": "Join UnitOfMeasure to PricingUnits.csv (AccountTypes contains EA) -> DistinctUnits; ConsumedQuantity = Quantity * PricingBlockSize.",
    },
    {
        "source_column": "Date, BillingPeriodStartDate, BillingPeriodEndDate",
        "target_column": "ChargePeriodStart, ChargePeriodEnd, BillingPeriodStart, BillingPeriodEnd",
        "rule": "Convert Azure daily Date to 24h [start, start+1d) window and billing period boundaries.",
    },
    {
        "source_column": "ResourceLocation + Regions.csv",
        "target_column": "RegionId, RegionName",
        "rule": "Lowercase ResourceLocation joined against Regions.csv OriginalValue.",
    },
    {
        "source_column": "ConsumedService, ResourceId + Services.csv",
        "target_column": "ServiceName, ServiceCategory, PublisherName",
        "rule": "Extract ARM resource type from ResourceId (/providers/<ns>/<type>) and join Services.csv; fallback to MeterCategory/ServiceFamily.",
    },
    {
        "source_column": "ChargeType, PricingModel",
        "target_column": "ChargeCategory, PricingCategory, CommitmentDiscountStatus",
        "rule": "Usage/UnusedSavingsPlan -> ChargeCategory='Usage'; Purchase -> 'Purchase'; OnDemand/Spot -> 'Standard'; Reservation/SavingsPlan -> 'Committed'.",
    },
]

# Documented AWS CUR / CUR 2.0 -> FOCUS 1.0 mapping specification (reference only)
AWS_CUR_TO_FOCUS_SPEC: List[Dict[str, str]] = [
    {
        "aws_cur_column": "lineItem/UnblendedCost (CUR 1.0) | line_item_unblended_cost (CUR 2.0)",
        "focus_column": "BilledCost",
        "rule": (
            "Maps to BilledCost for Usage/Tax/Fee/Credit line items. NEVER blindly map "
            "UnblendedCost to EffectiveCost because RI/Savings Plan upfront amortization "
            "and EDP/private discounts alter effective cost."
        ),
    },
    {
        "aws_cur_column": "reservation/EffectiveCost | savingsPlan/SavingsPlanEffectiveCost",
        "focus_column": "EffectiveCost",
        "rule": (
            "Use reservation/EffectiveCost for RI-covered rows and "
            "savingsPlan/SavingsPlanEffectiveCost for Savings Plan rows; fall back to "
            "net_unblended_cost or unblended_cost ONLY for pure On-Demand usage without amortization."
        ),
    },
    {
        "aws_cur_column": "pricing/publicOnDemandCost",
        "focus_column": "ListCost",
        "rule": "Maps public on-demand cost (when populated) to ListCost.",
    },
    {
        "aws_cur_column": "lineItem/UsageAmount, pricing/unit",
        "focus_column": "ConsumedQuantity, ConsumedUnit",
        "rule": "Maps AWS metered usage quantity and unit.",
    },
    {
        "aws_cur_column": "lineItem/UsageStartDate, lineItem/UsageEndDate",
        "focus_column": "ChargePeriodStart, ChargePeriodEnd",
        "rule": "Maps inclusive start and exclusive end UTC timestamps.",
    },
    {
        "aws_cur_column": "lineItem/LineItemType",
        "focus_column": "ChargeCategory",
        "rule": "Usage/DiscountedUsage/SavingsPlanCoveredUsage -> Usage; Fee/RIFee/SavingsPlanUpfrontFee -> Purchase; Credit -> Credit; Tax -> Tax; Refund/EdpDiscount -> Adjustment.",
    },
    {
        "aws_cur_column": "lineItem/ProductCode, product/servicecode, lineItem/ResourceId",
        "focus_column": "ServiceName, ResourceId",
        "rule": "Preserves AWS product code/service name and ARN ResourceId.",
    },
]

AZURE_CHARGE_CATEGORY_MAP: Dict[str, str] = {
    "Usage": "Usage",
    "Purchase": "Purchase",
    "UnusedSavingsPlan": "Usage",
    "UnusedReservation": "Usage",
    "Credit": "Credit",
    "Tax": "Tax",
    "Adjustment": "Adjustment",
}

AZURE_PRICING_CATEGORY_MAP: Dict[str, str] = {
    "OnDemand": "Standard",
    "Spot": "Dynamic",
    "Reservation": "Committed",
    "SavingsPlan": "Committed",
}

AWS_LINE_ITEM_TYPE_TO_CHARGE_CATEGORY: Dict[str, str] = {
    "Usage": "Usage",
    "DiscountedUsage": "Usage",
    "SavingsPlanCoveredUsage": "Usage",
    "Fee": "Purchase",
    "RIFee": "Purchase",
    "SavingsPlanRecurringFee": "Purchase",
    "SavingsPlanUpfrontFee": "Purchase",
    "Credit": "Credit",
    "Tax": "Tax",
    "Refund": "Adjustment",
    "EdpDiscount": "Adjustment",
    "PrivateRateDiscount": "Adjustment",
}
