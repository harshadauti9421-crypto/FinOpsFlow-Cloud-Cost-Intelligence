"""FOCUS 1.0 normalization engine for standardized FOCUS inputs, native Azure EA
exports, and documented AWS CUR schema mappings.

Outputs Snappy-compressed Parquet files plus mapping, schema-validation, and
invalid-record reports while preserving all raw source data unchanged.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from data_engineering.focus_normalization.focus_schema import (
    FOCUS_1_0_CORE_COLUMNS,
    FOCUS_DATETIME_COLUMNS,
    FOCUS_NUMERIC_COLUMNS,
    FOCUS_VERSION,
    FocusValidationReport,
    validate_focus_dataframe,
)
from data_engineering.focus_normalization.mapping_config import (
    AWS_CUR_TO_FOCUS_SPEC,
    AWS_LINE_ITEM_TYPE_TO_CHARGE_CATEGORY,
    AZURE_CHARGE_CATEGORY_MAP,
    AZURE_EA_MAPPING_RULES,
    AZURE_PRICING_CATEGORY_MAP,
    FOCUS_PASSTHROUGH_RULES,
)
from data_engineering.ingestion.dataset_registry import (
    NORMALIZED_DATA_DIR,
    RAW_DATA_DIR,
    REPORTS_DIR,
)
from data_engineering.ingestion.ingest_datasets import (
    ingest_azure_ea_billing,
    ingest_focus_sample,
    ingest_reference_table,
)


_RESOURCE_TYPE_RE = re.compile(r"/providers/([^/]+/[^/]+)", re.IGNORECASE)


@dataclass
class NormalizationOutput:
    """Result metadata from normalizing one dataset scope to FOCUS 1.0 Parquet."""

    dataset_key: str
    parquet_path: Path
    parquet_size_bytes: int
    row_count: int
    column_count: int
    normalization_seconds: float
    validation_report: FocusValidationReport
    mapping_report: Dict[str, Any]
    invalid_records_summary: Dict[str, Any]


def _extract_tag_helper_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Safely extract common JSON tag keys without inventing missing values."""
    if "Tags" not in df.columns:
        return df
    apps: List[Optional[str]] = []
    envs: List[Optional[str]] = []
    bus: List[Optional[str]] = []
    ccs: List[Optional[str]] = []

    for raw in df["Tags"]:
        if pd.isna(raw):
            apps.append(None)
            envs.append(None)
            bus.append(None)
            ccs.append(None)
            continue
        text = str(raw).strip()
        if not text.startswith("{"):
            apps.append(None)
            envs.append(None)
            bus.append(None)
            ccs.append(None)
            continue
        try:
            obj = json.loads(text)
            if not isinstance(obj, dict):
                raise ValueError("not dict")
            apps.append(obj.get("application"))
            envs.append(obj.get("environment") or obj.get("env"))
            bus.append(obj.get("business_unit") or obj.get("org") or obj.get("Cost department"))
            ccs.append(obj.get("CostCenter"))
        except (json.JSONDecodeError, ValueError):
            apps.append(None)
            envs.append(None)
            bus.append(None)
            ccs.append(None)

    df["tag_application"] = pd.Series(apps, index=df.index, dtype="string")
    df["tag_environment"] = pd.Series(envs, index=df.index, dtype="string")
    df["tag_business_unit"] = pd.Series(bus, index=df.index, dtype="string")
    df["tag_cost_center"] = pd.Series(ccs, index=df.index, dtype="string")
    return df


def _cast_focus_types(df: pd.DataFrame) -> pd.DataFrame:
    """Cast FOCUS datetime and numeric columns to Arrow/DuckDB-friendly types."""
    for col in FOCUS_DATETIME_COLUMNS:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")
    for col in FOCUS_NUMERIC_COLUMNS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("float64")
    return df


def _build_invalid_records_summary(
    flagged_df: pd.DataFrame, dataset_key: str, max_sample_rows: int = 25
) -> Dict[str, Any]:
    """Summarize flagged records cleanly for JSON serialization."""
    if flagged_df.empty:
        return {"dataset_key": dataset_key, "flagged_count": 0, "reason_counts": {}, "sample_rows": []}

    reason_counts = {
        str(k): int(v)
        for k, v in flagged_df["validation_issue_reason"].value_counts().items()
    }
    preview_cols = [
        c
        for c in (
            "Id",
            "ProviderName",
            "ServiceName",
            "ChargeCategory",
            "BillingCurrency",
            "BilledCost",
            "EffectiveCost",
            "ChargePeriodStart",
            "validation_issue_reason",
        )
        if c in flagged_df.columns
    ]
    sample_df = flagged_df[preview_cols].head(max_sample_rows).copy()
    for col in sample_df.columns:
        if pd.api.types.is_datetime64_any_dtype(sample_df[col]):
            sample_df[col] = sample_df[col].astype(str)
    sample_rows = json.loads(sample_df.to_json(orient="records"))
    return {
        "dataset_key": dataset_key,
        "flagged_count": int(len(flagged_df)),
        "reason_counts": reason_counts,
        "sample_rows": sample_rows,
    }


def _write_phase3_artifacts(
    df: pd.DataFrame,
    dataset_key: str,
    parquet_filename: str,
    normalized_dir: Path,
    reports_dir: Path,
    validation_report: FocusValidationReport,
    mapping_report: Dict[str, Any],
    invalid_summary: Dict[str, Any],
    start_time: float,
) -> NormalizationOutput:
    """Persist Parquet dataset and JSON audit reports."""
    normalized_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    parquet_path = normalized_dir / parquet_filename
    df.to_parquet(parquet_path, engine="pyarrow", compression="snappy", index=False)
    elapsed = round(time.perf_counter() - start_time, 4)

    (reports_dir / f"schema_validation_{dataset_key}.json").write_text(
        json.dumps(validation_report.to_dict(), indent=2), encoding="utf-8"
    )
    (reports_dir / f"mapping_report_{dataset_key}.json").write_text(
        json.dumps(mapping_report, indent=2), encoding="utf-8"
    )
    (reports_dir / f"invalid_records_{dataset_key}.json").write_text(
        json.dumps(invalid_summary, indent=2), encoding="utf-8"
    )

    return NormalizationOutput(
        dataset_key=dataset_key,
        parquet_path=parquet_path,
        parquet_size_bytes=parquet_path.stat().st_size,
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        normalization_seconds=elapsed,
        validation_report=validation_report,
        mapping_report=mapping_report,
        invalid_records_summary=invalid_summary,
    )


def normalize_focus_sample(
    raw_dir: Path = RAW_DATA_DIR,
    normalized_dir: Path = NORMALIZED_DATA_DIR,
    reports_dir: Path = REPORTS_DIR,
    nrows: Optional[int] = None,
) -> NormalizationOutput:
    """Validate and standardize the already-FOCUS 1.0 multi-cloud sample dataset."""
    t0 = time.perf_counter()
    ingestion = ingest_focus_sample(raw_dir=raw_dir, nrows=nrows, spec_key="focus_sample_100k")
    df = ingestion.df.copy()

    # Track non-canonical ChargeCategory casing before normalization
    raw_cc_counts = df["ChargeCategory"].value_counts(dropna=False).to_dict()
    case_fix_mask = df["ChargeCategory"].notna() & (
        df["ChargeCategory"].astype(str).str.strip() == "usage"
    )
    case_fix_count = int(case_fix_mask.sum())
    df["ChargeCategory"] = df["ChargeCategory"].astype("string").str.strip()
    df.loc[case_fix_mask, "ChargeCategory"] = "Usage"

    df = _cast_focus_types(df)
    df = _extract_tag_helper_columns(df)

    # Lineage & audit flags (preserve all financial rows!)
    df["dataset_scope"] = pd.Series(ingestion.spec.organization_scope, index=df.index, dtype="string")
    df["source_input_kind"] = pd.Series(ingestion.spec.input_kind, index=df.index, dtype="string")
    df["focus_version"] = pd.Series(FOCUS_VERSION, index=df.index, dtype="string")
    df["dq_charge_category_normalized"] = case_fix_mask
    df["dq_has_missing_currency"] = df["BillingCurrency"].isna()
    df["dq_has_negative_billed_cost"] = df["BilledCost"] < 0

    validation_report, flagged_df = validate_focus_dataframe(df, dataset_key="focus_sample_100k")
    invalid_summary = _build_invalid_records_summary(flagged_df, "focus_sample_100k")

    mapping_report: Dict[str, Any] = {
        "dataset_key": "focus_sample_100k",
        "source_classification": ingestion.spec.classification,
        "input_kind": ingestion.spec.input_kind,
        "focus_version": FOCUS_VERSION,
        "rules_applied": FOCUS_PASSTHROUGH_RULES,
        "transformations_recorded": {
            "charge_category_case_normalized_rows": case_fix_count,
            "raw_charge_category_counts": {str(k): int(v) for k, v in raw_cc_counts.items()},
            "extracted_tag_columns": [
                "tag_application",
                "tag_environment",
                "tag_business_unit",
                "tag_cost_center",
            ],
        },
        "cost_reconciliation": {
            "billed_cost_sum": round(float(df["BilledCost"].sum()), 4),
            "effective_cost_sum": round(float(df["EffectiveCost"].sum()), 4),
            "list_cost_sum": round(float(df["ListCost"].sum(skipna=True)), 4),
            "contracted_cost_sum": round(float(df["ContractedCost"].sum(skipna=True)), 4),
            "note": (
                "61,920 rows have EffectiveCost == 0 while BilledCost != 0 in the upstream "
                "FOCUS-Sample-Data release; both columns are preserved without alteration."
            ),
        },
        "limitations": [
            "Input is already normalized to FOCUS 1.0; native raw provider fields are not present.",
            "CommitmentDiscount* columns are populated on ~0.24% of rows (243/100,000).",
            "ChargeClass is 100% null in this sample.",
        ],
    }

    return _write_phase3_artifacts(
        df=df,
        dataset_key="focus_sample_100k",
        parquet_filename="focus_sample_100k.parquet",
        normalized_dir=normalized_dir,
        reports_dir=reports_dir,
        validation_report=validation_report,
        mapping_report=mapping_report,
        invalid_summary=invalid_summary,
        start_time=t0,
    )


def _extract_arm_resource_type(resource_id: pd.Series) -> pd.Series:
    """Parse '/providers/<namespace>/<type>' from Azure ARM ResourceId."""
    extracted = resource_id.astype("string").str.extract(_RESOURCE_TYPE_RE, expand=False)
    return extracted.str.lower()


def normalize_azure_ea_to_focus(
    raw_dir: Path = RAW_DATA_DIR,
    normalized_dir: Path = NORMALIZED_DATA_DIR,
    reports_dir: Path = REPORTS_DIR,
    reconcile_with_official_focus: bool = True,
) -> NormalizationOutput:
    """Map native Microsoft EA Actual + Amortized exports + reference CSVs to FOCUS 1.0."""
    t0 = time.perf_counter()

    act_ing = ingest_azure_ea_billing("azure_ea_actual", raw_dir=raw_dir)
    amo_ing = ingest_azure_ea_billing("azure_ea_amortized", raw_dir=raw_dir)
    pu_df = ingest_reference_table("ref_pricing_units", raw_dir=raw_dir).df
    reg_df = ingest_reference_table("ref_regions", raw_dir=raw_dir).df
    svc_df = ingest_reference_table("ref_services", raw_dir=raw_dir).df

    act = act_ing.df.copy()
    amo = amo_ing.df.copy()

    # Split Actual (Usage + Purchase) and Amortized (Usage + UnusedSavingsPlan)
    act_usage = act[act["ChargeType"] == "Usage"].copy()
    act_purchase = act[act["ChargeType"] == "Purchase"].copy()
    amo_usage = amo[amo["ChargeType"] == "Usage"].copy()
    amo_unused = amo[amo["ChargeType"] == "UnusedSavingsPlan"].copy()

    join_keys = [
        "Date",
        "SubscriptionId",
        "ResourceId",
        "MeterId",
        "Quantity",
        "PricingModel",
        "ReservationId",
        "benefitId",
    ]
    for frame in (act_usage, amo_usage):
        for k in join_keys:
            if k not in frame.columns:
                frame[k] = ""
        frame["_row_seq"] = frame.groupby(join_keys, dropna=False).cumcount()

    amo_lookup = amo_usage[join_keys + ["_row_seq", "CostInBillingCurrency"]].rename(
        columns={"CostInBillingCurrency": "_amo_cost"}
    )
    merged_usage = act_usage.merge(
        amo_lookup, on=join_keys + ["_row_seq"], how="left", validate="one_to_one"
    )
    merged_usage["_billed_cost"] = merged_usage["CostInBillingCurrency"].astype("float64")
    merged_usage["_effective_cost"] = (
        merged_usage["_amo_cost"].fillna(merged_usage["CostInBillingCurrency"]).astype("float64")
    )
    merged_usage["_commitment_status"] = np.where(
        merged_usage["PricingModel"].isin(["Reservation", "SavingsPlan"]), "Used", None
    )

    act_purchase["_billed_cost"] = act_purchase["CostInBillingCurrency"].astype("float64")
    act_purchase["_effective_cost"] = 0.0  # Upfront purchase amortized into usage/unused rows
    act_purchase["_commitment_status"] = None

    amo_unused["_billed_cost"] = 0.0  # Already billed at upfront purchase time
    amo_unused["_effective_cost"] = amo_unused["CostInBillingCurrency"].astype("float64")
    amo_unused["_commitment_status"] = "Unused"

    combined = pd.concat([merged_usage, act_purchase, amo_unused], ignore_index=True)

    # Enrich with PricingUnits.csv (EA scope)
    pu_ea = pu_df[pu_df["AccountTypes"].astype(str).str.contains("EA", na=False)].drop_duplicates(
        subset=["UnitOfMeasure"]
    )
    combined = combined.merge(
        pu_ea[["UnitOfMeasure", "PricingBlockSize", "DistinctUnits"]],
        on="UnitOfMeasure",
        how="left",
    )
    combined["PricingBlockSize"] = pd.to_numeric(
        combined["PricingBlockSize"], errors="coerce"
    ).fillna(1.0)
    combined["DistinctUnits"] = combined["DistinctUnits"].fillna(combined["UnitOfMeasure"])

    # Enrich with Regions.csv
    reg_clean = reg_df.copy()
    reg_clean["_loc_key"] = reg_clean["OriginalValue"].astype(str).str.strip().str.lower()
    reg_clean = reg_clean.drop_duplicates(subset=["_loc_key"])
    combined["_loc_key"] = combined["ResourceLocation"].astype(str).str.strip().str.lower()
    combined = combined.merge(
        reg_clean[["_loc_key", "RegionId", "RegionName"]], on="_loc_key", how="left"
    )

    # Enrich with Services.csv (ConsumedService + parsed ARM ResourceType)
    svc_clean = svc_df.copy()
    svc_clean["_cs_key"] = svc_clean["ConsumedService"].fillna("").astype(str).str.strip().str.lower()
    svc_clean["_rt_key"] = svc_clean["ResourceType"].fillna("").astype(str).str.strip().str.lower()
    svc_clean = svc_clean.drop_duplicates(subset=["_cs_key", "_rt_key"])

    combined["_cs_key"] = combined["ConsumedService"].fillna("").astype(str).str.strip().str.lower()
    combined["_rt_key"] = _extract_arm_resource_type(combined["ResourceId"]).fillna("")
    combined = combined.merge(
        svc_clean[
            [
                "_cs_key",
                "_rt_key",
                "ServiceName",
                "ServiceCategory",
                "PublisherName",
            ]
        ].rename(columns={"PublisherName": "_svc_publisher"}),
        on=["_cs_key", "_rt_key"],
        how="left",
    )

    # Map dates
    charge_start = pd.to_datetime(combined["Date"], errors="coerce")
    charge_end = charge_start + pd.Timedelta(days=1)
    bill_start = pd.to_datetime(combined["BillingPeriodStartDate"], errors="coerce")
    bill_end = pd.to_datetime(combined["BillingPeriodEndDate"], errors="coerce") + pd.Timedelta(days=1)

    qty = pd.to_numeric(combined["Quantity"], errors="coerce").astype("float64")
    payg = pd.to_numeric(combined["PayGPrice"], errors="coerce").astype("float64")
    unit_price = pd.to_numeric(combined["UnitPrice"], errors="coerce").astype("float64")
    is_purchase_or_unused = combined["ChargeType"].isin(["Purchase", "UnusedSavingsPlan"])

    list_cost = np.where(is_purchase_or_unused, 0.0, payg * qty)
    contracted_cost = np.where(is_purchase_or_unused, 0.0, unit_price * qty)

    focus_df = pd.DataFrame(
        {
            "Id": pd.Series([f"az-ea-{i+1}" for i in range(len(combined))], dtype="string"),
            "AvailabilityZone": combined["AvailabilityZone"].astype("string"),
            "BilledCost": combined["_billed_cost"].astype("float64"),
            "BillingAccountId": combined["BillingAccountId"].astype("string"),
            "BillingAccountName": combined["BillingAccountName"].astype("string"),
            "BillingCurrency": combined["BillingCurrencyCode"].astype("string"),
            "BillingPeriodStart": bill_start,
            "BillingPeriodEnd": bill_end,
            "ChargeCategory": combined["ChargeType"].map(AZURE_CHARGE_CATEGORY_MAP).fillna("Other").astype("string"),
            "ChargeClass": pd.Series([None] * len(combined), dtype="string"),
            "ChargeDescription": combined["MeterName"].astype("string"),
            "ChargeFrequency": combined["Frequency"].astype("string"),
            "ChargePeriodStart": charge_start,
            "ChargePeriodEnd": charge_end,
            "CommitmentDiscountCategory": np.where(
                combined["ReservationId"].notna(),
                "Usage",
                np.where(combined["benefitId"].notna(), "Spend", None),
            ),
            "CommitmentDiscountId": combined["ReservationId"].fillna(combined["benefitId"]).astype("string"),
            "CommitmentDiscountName": combined["ReservationName"].fillna(combined["benefitName"]).astype("string"),
            "CommitmentDiscountStatus": pd.Series(combined["_commitment_status"], dtype="string"),
            "CommitmentDiscountType": np.where(
                combined["PricingModel"].isin(["Reservation", "SavingsPlan"]),
                combined["PricingModel"],
                None,
            ),
            "ConsumedQuantity": (qty * combined["PricingBlockSize"]).astype("float64"),
            "ConsumedUnit": combined["DistinctUnits"].astype("string"),
            "ContractedCost": contracted_cost.astype("float64"),
            "ContractedUnitPrice": unit_price,
            "EffectiveCost": combined["_effective_cost"].astype("float64"),
            "InvoiceIssuerName": pd.Series("Microsoft", index=combined.index, dtype="string"),
            "ListCost": list_cost.astype("float64"),
            "ListUnitPrice": payg,
            "PricingCategory": combined["PricingModel"].map(AZURE_PRICING_CATEGORY_MAP).fillna("Other").astype("string"),
            "PricingQuantity": qty,
            "PricingUnit": combined["DistinctUnits"].astype("string"),
            "ProviderName": pd.Series("Microsoft", index=combined.index, dtype="string"),
            "PublisherName": combined["_svc_publisher"].fillna(combined["PublisherName"]).astype("string"),
            "RegionId": combined["RegionId"].fillna(combined["ResourceLocation"]).astype("string"),
            "RegionName": combined["RegionName"].fillna(combined["ResourceLocation"]).astype("string"),
            "ResourceId": combined["ResourceId"].astype("string"),
            "ResourceName": combined["ResourceName"].astype("string"),
            "ResourceType": combined["_rt_key"].replace("", pd.NA).astype("string"),
            "ServiceCategory": combined["ServiceCategory"].fillna(combined["ServiceFamily"]).astype("string"),
            "ServiceName": combined["ServiceName"].fillna(combined["MeterCategory"]).astype("string"),
            "SkuId": combined["PartNumber"].astype("string"),
            "SkuPriceId": combined["MeterId"].astype("string"),
            "SubAccountId": combined["SubscriptionId"].astype("string"),
            "SubAccountName": combined["SubscriptionName"].astype("string"),
            "Tags": combined["Tags"].astype("string"),
            # Preserved Azure EA context extensions
            "x_ResourceGroupName": combined["ResourceGroup"].astype("string"),
            "x_CostCenter": combined["CostCenter"].astype("string"),
            "x_MeterCategory": combined["MeterCategory"].astype("string"),
            "x_MeterId": combined["MeterId"].astype("string"),
            "x_PricingUnitDescription": combined["UnitOfMeasure"].astype("string"),
            "x_PricingBlockSize": combined["PricingBlockSize"].astype("float64"),
            "dataset_scope": pd.Series(act_ing.spec.organization_scope, index=combined.index, dtype="string"),
            "source_input_kind": pd.Series("native_azure_ea_combined", index=combined.index, dtype="string"),
            "focus_version": pd.Series(FOCUS_VERSION, index=combined.index, dtype="string"),
        }
    )

    focus_df = _extract_tag_helper_columns(focus_df)
    focus_df["dq_charge_category_normalized"] = False
    focus_df["dq_has_missing_currency"] = focus_df["BillingCurrency"].isna()
    focus_df["dq_has_negative_billed_cost"] = focus_df["BilledCost"] < 0

    validation_report, flagged_df = validate_focus_dataframe(focus_df, dataset_key="azure_ea_demo")
    invalid_summary = _build_invalid_records_summary(flagged_df, "azure_ea_demo")

    reconciliation: Dict[str, Any] = {
        "mapped_row_count": int(len(focus_df)),
        "mapped_billed_cost_sum": round(float(focus_df["BilledCost"].sum()), 4),
        "mapped_effective_cost_sum": round(float(focus_df["EffectiveCost"].sum()), 4),
        "mapped_list_cost_sum": round(float(focus_df["ListCost"].sum()), 4),
        "mapped_contracted_cost_sum": round(float(focus_df["ContractedCost"].sum()), 4),
    }

    if reconcile_with_official_focus:
        official = pd.read_csv(
            raw_dir / "microsoft_toolkit" / "examples" / "EA-Cost-FOCUS_1.0.csv",
            usecols=["BilledCost", "EffectiveCost", "ListCost", "ContractedCost"],
            low_memory=False,
        )
        reconciliation["official_microsoft_focus_row_count"] = int(len(official))
        reconciliation["official_billed_cost_sum"] = round(float(official["BilledCost"].sum()), 4)
        reconciliation["official_effective_cost_sum"] = round(float(official["EffectiveCost"].sum()), 4)
        reconciliation["billed_cost_diff"] = round(
            reconciliation["mapped_billed_cost_sum"] - reconciliation["official_billed_cost_sum"], 4
        )
        reconciliation["effective_cost_diff"] = round(
            reconciliation["mapped_effective_cost_sum"] - reconciliation["official_effective_cost_sum"], 4
        )

    mapping_report: Dict[str, Any] = {
        "dataset_key": "azure_ea_demo",
        "source_classification": act_ing.spec.classification,
        "input_kind": "native_azure_ea_combined",
        "focus_version": FOCUS_VERSION,
        "rules_applied": AZURE_EA_MAPPING_RULES,
        "cost_reconciliation": reconciliation,
        "limitations": [
            "Derived from Microsoft Enterprise Agreement (EA) demo account exports, not production billing.",
            "ListCost and ContractedCost are computed from PayGPrice*Quantity and UnitPrice*Quantity; rounding/credit nuances on 0-cost rows can differ slightly from Microsoft internal export rounding.",
            "Covers 19 contiguous days (2024-06-01 to 2024-06-19).",
        ],
    }

    return _write_phase3_artifacts(
        df=focus_df,
        dataset_key="azure_ea_demo",
        parquet_filename="azure_ea_focus_1_0.parquet",
        normalized_dir=normalized_dir,
        reports_dir=reports_dir,
        validation_report=validation_report,
        mapping_report=mapping_report,
        invalid_summary=invalid_summary,
        start_time=t0,
    )


def map_aws_cur_dataframe(cur_df: pd.DataFrame) -> tuple[pd.DataFrame, List[str]]:
    """Map an authentic AWS CUR 1.0/2.0 DataFrame to FOCUS 1.0 columns.

    Never blindly maps UnblendedCost to EffectiveCost when commitment columns
    are absent; records explicit caveats whenever reservation/SavingsPlan
    amortization fields are missing.
    """
    notes: List[str] = []
    # Support both legacy CUR ('lineItem/UnblendedCost') and CUR 2.0 ('line_item_unblended_cost')
    def _col(*candidates: str) -> pd.Series:
        for name in candidates:
            if name in cur_df.columns:
                return cur_df[name]
        return pd.Series([pd.NA] * len(cur_df), index=cur_df.index)

    unblended = pd.to_numeric(
        _col("lineItem/UnblendedCost", "line_item_unblended_cost"), errors="coerce"
    )
    ri_eff = pd.to_numeric(
        _col("reservation/EffectiveCost", "reservation_effective_cost"), errors="coerce"
    )
    sp_eff = pd.to_numeric(
        _col("savingsPlan/SavingsPlanEffectiveCost", "savings_plan_savings_plan_effective_cost"),
        errors="coerce",
    )
    line_type = _col("lineItem/LineItemType", "line_item_line_item_type").astype("string")

    has_ri = not ri_eff.isna().all()
    has_sp = not sp_eff.isna().all()
    if not has_ri and not has_sp:
        notes.append(
            "AWS CUR commitment amortization columns (reservation/EffectiveCost, "
            "savingsPlan/SavingsPlanEffectiveCost) not present; EffectiveCost left null on "
            "commitment-covered rows instead of blindly copying UnblendedCost."
        )
        effective_cost = np.where(line_type == "Usage", unblended, np.nan)
    else:
        effective_cost = sp_eff.fillna(ri_eff).fillna(
            pd.Series(np.where(line_type == "Usage", unblended, np.nan), index=cur_df.index)
        )

    mapped = pd.DataFrame(
        {
            "Id": _col("identity/LineItemId", "identity_line_item_id").astype("string"),
            "BilledCost": unblended.astype("float64"),
            "EffectiveCost": pd.Series(effective_cost, index=cur_df.index, dtype="float64"),
            "ListCost": pd.to_numeric(
                _col("pricing/publicOnDemandCost", "pricing_public_on_demand_cost"), errors="coerce"
            ).astype("float64"),
            "BillingAccountId": _col("bill/PayerAccountId", "bill_payer_account_id").astype("string"),
            "BillingCurrency": _col("lineItem/CurrencyCode", "line_item_currency_code").astype("string"),
            "BillingPeriodStart": pd.to_datetime(
                _col("bill/BillingPeriodStartDate", "bill_billing_period_start_date"), errors="coerce"
            ),
            "BillingPeriodEnd": pd.to_datetime(
                _col("bill/BillingPeriodEndDate", "bill_billing_period_end_date"), errors="coerce"
            ),
            "ChargeCategory": line_type.map(AWS_LINE_ITEM_TYPE_TO_CHARGE_CATEGORY).fillna("Other").astype("string"),
            "ChargePeriodStart": pd.to_datetime(
                _col("lineItem/UsageStartDate", "line_item_usage_start_date"), errors="coerce"
            ),
            "ChargePeriodEnd": pd.to_datetime(
                _col("lineItem/UsageEndDate", "line_item_usage_end_date"), errors="coerce"
            ),
            "ConsumedQuantity": pd.to_numeric(
                _col("lineItem/UsageAmount", "line_item_usage_amount"), errors="coerce"
            ).astype("float64"),
            "ConsumedUnit": _col("pricing/unit", "pricing_unit").astype("string"),
            "InvoiceIssuerName": pd.Series("Amazon Web Services, Inc.", index=cur_df.index, dtype="string"),
            "ProviderName": pd.Series("AWS", index=cur_df.index, dtype="string"),
            "PublisherName": pd.Series("Amazon Web Services, Inc.", index=cur_df.index, dtype="string"),
            "RegionId": _col("product/regionCode", "product_region_code").astype("string"),
            "ResourceId": _col("lineItem/ResourceId", "line_item_resource_id").astype("string"),
            "ServiceCategory": _col("product/productFamily", "product_product_family").astype("string"),
            "ServiceName": _col("lineItem/ProductCode", "line_item_product_code").astype("string"),
        }
    )
    return mapped, notes


def normalize_aws_cur_to_focus(
    cur_df: pd.DataFrame,
    dataset_key: str = "aws_cur_upload",
    normalized_dir: Path = NORMALIZED_DATA_DIR,
    reports_dir: Path = REPORTS_DIR,
) -> NormalizationOutput:
    """Clean, map, validate, and export an AWS CUR 1.0/2.0 DataFrame to FOCUS 1.0 Parquet."""
    from data_engineering.cleaning.cleaner import clean_billing_dataframe

    t0 = time.perf_counter()
    cleaned_df, _, clean_report = clean_billing_dataframe(
        cur_df, dataset_key=dataset_key, processed_dir=None, reports_dir=reports_dir
    )
    mapped_df, notes = map_aws_cur_dataframe(cleaned_df)
    mapped_df["dataset_scope"] = pd.Series(dataset_key, index=mapped_df.index, dtype="string")
    mapped_df["source_input_kind"] = pd.Series("native_aws_cur", index=mapped_df.index, dtype="string")
    mapped_df["focus_version"] = pd.Series(FOCUS_VERSION, index=mapped_df.index, dtype="string")

    unmappable_or_missing_focus = [
        col for col in FOCUS_1_0_CORE_COLUMNS if col not in mapped_df.columns
    ]
    recognized_aws_cur_cols = {
        "identity/LineItemId",
        "identity_line_item_id",
        "bill/PayerAccountId",
        "bill_payer_account_id",
        "bill/BillingPeriodStartDate",
        "bill_billing_period_start_date",
        "bill/BillingPeriodEndDate",
        "bill_billing_period_end_date",
        "lineItem/UsageStartDate",
        "line_item_usage_start_date",
        "lineItem/UsageEndDate",
        "line_item_usage_end_date",
        "lineItem/LineItemType",
        "line_item_line_item_type",
        "lineItem/UnblendedCost",
        "line_item_unblended_cost",
        "reservation/EffectiveCost",
        "reservation_effective_cost",
        "savingsPlan/SavingsPlanEffectiveCost",
        "savings_plan_savings_plan_effective_cost",
        "pricing/publicOnDemandCost",
        "pricing_public_on_demand_cost",
        "lineItem/CurrencyCode",
        "line_item_currency_code",
        "lineItem/UsageAmount",
        "line_item_usage_amount",
        "pricing/unit",
        "pricing_unit",
        "lineItem/ProductCode",
        "line_item_product_code",
        "product/productFamily",
        "product_product_family",
        "product/regionCode",
        "product_region_code",
        "lineItem/ResourceId",
        "line_item_resource_id",
    }
    unsupported_source_columns = [
        col for col in cur_df.columns if col not in recognized_aws_cur_cols
    ]
    pre_unblended_col = next(
        (c for c in ("lineItem/UnblendedCost", "line_item_unblended_cost") if c in cur_df.columns),
        None,
    )
    pre_unblended_sum = (
        round(float(pd.to_numeric(cur_df[pre_unblended_col], errors="coerce").sum(skipna=True)), 4)
        if pre_unblended_col
        else 0.0
    )

    validation_report, flagged_df = validate_focus_dataframe(mapped_df, dataset_key=dataset_key)
    invalid_summary = _build_invalid_records_summary(flagged_df, dataset_key)

    post_billed_sum = round(float(mapped_df["BilledCost"].sum(skipna=True)), 4)
    mapping_report: Dict[str, Any] = {
        "dataset_key": dataset_key,
        "source_classification": "native_aws_cur",
        "input_kind": "native_aws_cur",
        "focus_version": FOCUS_VERSION,
        "rules_applied": AWS_CUR_TO_FOCUS_SPEC,
        "mapped_focus_columns": [col for col in mapped_df.columns if col in FOCUS_1_0_CORE_COLUMNS],
        "unmapped_optional_focus_columns": unmappable_or_missing_focus,
        "unsupported_source_columns": unsupported_source_columns,
        "cleaning_summary": clean_report.to_dict(),
        "cost_reconciliation": {
            "source_row_count": int(len(cur_df)),
            "mapped_row_count": int(len(mapped_df)),
            "pre_normalization_unblended_cost_sum": pre_unblended_sum,
            "billed_cost_sum": post_billed_sum,
            "billed_cost_diff": round(post_billed_sum - pre_unblended_sum, 4),
            "effective_cost_sum": (
                round(float(mapped_df["EffectiveCost"].sum(skipna=True)), 4)
                if mapped_df["EffectiveCost"].notna().any()
                else None
            ),
        },
        "limitations": notes,
    }
    return _write_phase3_artifacts(
        df=mapped_df,
        dataset_key=dataset_key,
        parquet_filename=f"{dataset_key}_focus_1_0.parquet",
        normalized_dir=normalized_dir,
        reports_dir=reports_dir,
        validation_report=validation_report,
        mapping_report=mapping_report,
        invalid_summary=invalid_summary,
        start_time=t0,
    )


def get_aws_mapping_spec() -> List[Dict[str, str]]:
    """Return the documented AWS CUR -> FOCUS 1.0 mapping table."""
    return AWS_CUR_TO_FOCUS_SPEC
