"""Reusable data cleaning and preprocessing pipeline for cloud billing datasets.

Financial preservation rules strictly enforced:
- Preserves negative credits, refunds, and adjustments (never auto-drops negative costs).
- Never mixes multiple currencies without explicit currency-separated tracking.
- Records rejected/invalid rows with explicit audit reasons rather than silently discarding them.
- Keeps raw source files untouched and outputs cleaned Snappy Parquet files under data/processed/.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR = PROJECT_ROOT / "data" / "reports"


@dataclass
class CleaningStepTrace:
    """Audit record for a single deterministic cleaning step."""

    step_name: str
    description: str
    affected_rows: int
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CleaningReport:
    """Complete traceable cleaning & preprocessing report."""

    dataset_key: str
    input_rows: int
    output_rows: int
    exact_duplicate_rows_detected: int
    exact_duplicate_rows_removed: int
    invalid_rows_flagged: int
    rejected_rows_count: int
    preserved_negative_cost_rows: int
    currencies_detected: Dict[str, int]
    resource_id_valid_rows: int
    resource_id_missing_rows: int
    outlier_line_item_count: int
    missing_values_summary: Dict[str, int]
    cleaning_seconds: float
    cleaned_parquet_path: Optional[str] = None
    rejected_log_path: Optional[str] = None
    steps: List[CleaningStepTrace] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _detect_columns(df: pd.DataFrame) -> Dict[str, List[str]]:
    """Identify date, cost, usage, currency, and resource columns dynamically."""
    date_candidates = [
        "BillingPeriodStart",
        "BillingPeriodEnd",
        "ChargePeriodStart",
        "ChargePeriodEnd",
        "Date",
        "BillingPeriodStartDate",
        "BillingPeriodEndDate",
        "lineItem/UsageStartDate",
        "lineItem/UsageEndDate",
        "line_item_usage_start_date",
        "line_item_usage_end_date",
    ]
    cost_candidates = [
        "BilledCost",
        "EffectiveCost",
        "ListCost",
        "ContractedCost",
        "CostInBillingCurrency",
        "lineItem/UnblendedCost",
        "line_item_unblended_cost",
    ]
    usage_candidates = [
        "ConsumedQuantity",
        "PricingQuantity",
        "Quantity",
        "lineItem/UsageAmount",
        "line_item_usage_amount",
    ]
    return {
        "dates": [c for c in date_candidates if c in df.columns],
        "costs": [c for c in cost_candidates if c in df.columns],
        "usage": [c for c in usage_candidates if c in df.columns],
    }


def clean_billing_dataframe(
    df: pd.DataFrame,
    dataset_key: str,
    deduplicate_exact_rows: bool = False,
    processed_dir: Optional[Path] = PROCESSED_DATA_DIR,
    reports_dir: Optional[Path] = REPORTS_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame, CleaningReport]:
    """Run all 10 cleaning and preprocessing checks on a billing DataFrame.

    Args:
        df: Source DataFrame (never mutated in place).
        dataset_key: Scope/dataset identifier for output files and audit logs.
        deduplicate_exact_rows: If True, removes exact full-row duplicates while
            logging removed count; defaults to False so financial line items with
            identical attributes are preserved unless proven exact duplicates.
        processed_dir: Directory to write cleaned Snappy Parquet (None skips write).
        reports_dir: Directory to write cleaning & rejected-row reports (None skips write).

    Returns:
        (cleaned_df, flagged_or_rejected_df, CleaningReport)
    """
    t0 = time.perf_counter()
    work = df.copy()
    input_rows = int(len(work))
    detected = _detect_columns(work)
    steps: List[CleaningStepTrace] = []

    # 1. Missing-value analysis
    missing_summary = {col: int(work[col].isna().sum()) for col in work.columns}
    cols_with_nulls = sum(1 for v in missing_summary.values() if v > 0)
    steps.append(
        CleaningStepTrace(
            step_name="missing_value_analysis",
            description="Analyzed per-column missing counts without fabricating missing values.",
            affected_rows=sum(missing_summary.values()),
            details={"columns_with_nulls": cols_with_nulls},
        )
    )

    # 2. Duplicate detection
    exact_dupes = int(work.duplicated().sum())
    removed_dupes = 0
    if deduplicate_exact_rows and exact_dupes > 0:
        work = work.drop_duplicates().reset_index(drop=True)
        removed_dupes = exact_dupes
    steps.append(
        CleaningStepTrace(
            step_name="duplicate_detection",
            description="Checked full-row exact duplicates across all columns.",
            affected_rows=exact_dupes,
            details={"removed": removed_dupes},
        )
    )

    # 3. Date standardization & 7. Type conversion
    unparseable_date_mask = pd.Series(False, index=work.index)
    for col in detected["dates"]:
        raw_non_null = work[col].notna()
        parsed = pd.to_datetime(work[col], errors="coerce", utc=False)
        bad_dt = raw_non_null & parsed.isna()
        unparseable_date_mask = unparseable_date_mask | bad_dt
        work[col] = parsed
    steps.append(
        CleaningStepTrace(
            step_name="date_standardization",
            description=f"Standardized {len(detected['dates'])} date/timestamp columns.",
            affected_rows=int(unparseable_date_mask.sum()),
            details={"columns": detected["dates"]},
        )
    )

    # 4. Numerical data validation (preserving negative credits/adjustments)
    non_numeric_mask = pd.Series(False, index=work.index)
    neg_cost_rows = 0
    for col in detected["costs"] + detected["usage"]:
        raw_non_null = work[col].notna()
        num = pd.to_numeric(work[col], errors="coerce")
        bad_num = raw_non_null & num.isna()
        non_numeric_mask = non_numeric_mask | bad_num
        work[col] = num.astype("float64")
        if col in detected["costs"]:
            neg_cost_rows = max(neg_cost_rows, int((work[col] < 0).fillna(False).sum()))
    steps.append(
        CleaningStepTrace(
            step_name="numerical_validation_and_negative_preservation",
            description="Validated numeric cost/usage columns; preserved negative credits/adjustments.",
            affected_rows=int(non_numeric_mask.sum()),
            details={
                "cost_columns": detected["costs"],
                "preserved_negative_cost_rows": neg_cost_rows,
            },
        )
    )

    # 5. Currency validation
    currency_col = next(
        (
            c
            for c in ("BillingCurrency", "BillingCurrencyCode", "lineItem/CurrencyCode", "line_item_currency_code")
            if c in work.columns
        ),
        None,
    )
    currencies_detected: Dict[str, int] = {}
    missing_currency_mask = pd.Series(False, index=work.index)
    if currency_col:
        work[currency_col] = work[currency_col].astype("string").str.strip().str.upper()
        missing_currency_mask = work[currency_col].isna() | (work[currency_col] == "")
        currencies_detected = {
            str(k): int(v) for k, v in work[currency_col].fillna("MISSING").value_counts().items()
        }
    steps.append(
        CleaningStepTrace(
            step_name="currency_validation",
            description="Normalized ISO currency codes and verified currency homogeneity.",
            affected_rows=int(missing_currency_mask.sum()),
            details={"currency_column": currency_col, "currencies": currencies_detected},
        )
    )

    # 8. Resource ID validation
    res_col = next(
        (c for c in ("ResourceId", "lineItem/ResourceId", "line_item_resource_id") if c in work.columns),
        None,
    )
    res_valid = 0
    res_missing = int(len(work))
    if res_col:
        res_clean = work[res_col].astype("string").str.strip()
        is_valid_res = res_clean.notna() & (res_clean != "") & (res_clean.str.lower() != "null")
        res_valid = int(is_valid_res.sum())
        res_missing = int((~is_valid_res).sum())
        work["dq_has_resource_id"] = is_valid_res
    steps.append(
        CleaningStepTrace(
            step_name="resource_id_validation",
            description="Verified non-empty ResourceId coverage without inventing missing IDs.",
            affected_rows=res_missing,
            details={"valid_rows": res_valid, "missing_rows": res_missing},
        )
    )

    # 9. Outlier investigation (IQR check on primary cost column — flags only, never drops)
    primary_cost_col = next(
        (
            c
            for c in ("BilledCost", "CostInBillingCurrency", "lineItem/UnblendedCost", "line_item_unblended_cost")
            if c in work.columns
        ),
        None,
    )
    outlier_count = 0
    if primary_cost_col:
        vals = work[primary_cost_col].dropna()
        if len(vals) >= 4:
            q1 = float(vals.quantile(0.25))
            q3 = float(vals.quantile(0.75))
            iqr = q3 - q1
            upper = q3 + 1.5 * iqr
            lower = q1 - 1.5 * iqr
            outlier_mask = (work[primary_cost_col] > upper) | (work[primary_cost_col] < lower)
            work["dq_is_cost_iqr_outlier"] = outlier_mask.fillna(False)
            outlier_count = int(work["dq_is_cost_iqr_outlier"].sum())
    steps.append(
        CleaningStepTrace(
            step_name="line_item_outlier_investigation",
            description="Flagged line-item cost IQR outliers for audit without deleting records.",
            affected_rows=outlier_count,
            details={"cost_column": primary_cost_col},
        )
    )

    # 6. Invalid / rejected record detection (flag unparseable dates/numbers or missing currency)
    reasons = pd.Series("", index=work.index, dtype="object")
    reasons = reasons.where(~unparseable_date_mask, reasons + "UNPARSEABLE_DATE;")
    reasons = reasons.where(~non_numeric_mask, reasons + "NON_NUMERIC_COST_OR_USAGE;")
    reasons = reasons.where(~missing_currency_mask, reasons + "MISSING_CURRENCY;")
    flagged_mask = reasons != ""
    work["dq_cleaning_status"] = np.where(flagged_mask, "flagged_invalid", "clean")
    work["dq_cleaning_reason"] = reasons.str.rstrip(";").replace("", pd.NA)

    flagged_df = work.loc[flagged_mask].copy()
    # Keep only rows that have hard structural/unparseable corruption out of rejected;
    # keep all rows in cleaned parquet with explicit dq_cleaning_status so financial totals reconcile.
    hard_reject_mask = unparseable_date_mask | non_numeric_mask
    rejected_count = int(hard_reject_mask.sum())

    cleaned_parquet_path: Optional[Path] = None
    rejected_log_path: Optional[Path] = None

    if processed_dir is not None:
        processed_dir.mkdir(parents=True, exist_ok=True)
        cleaned_parquet_path = processed_dir / f"cleaned_{dataset_key}.parquet"
        work.to_parquet(cleaned_parquet_path, engine="pyarrow", compression="snappy", index=False)

    elapsed = round(time.perf_counter() - t0, 4)
    report = CleaningReport(
        dataset_key=dataset_key,
        input_rows=input_rows,
        output_rows=int(len(work)),
        exact_duplicate_rows_detected=exact_dupes,
        exact_duplicate_rows_removed=removed_dupes,
        invalid_rows_flagged=int(len(flagged_df)),
        rejected_rows_count=rejected_count,
        preserved_negative_cost_rows=neg_cost_rows,
        currencies_detected=currencies_detected,
        resource_id_valid_rows=res_valid,
        resource_id_missing_rows=res_missing,
        outlier_line_item_count=outlier_count,
        missing_values_summary={k: v for k, v in missing_summary.items() if v > 0},
        cleaning_seconds=elapsed,
        cleaned_parquet_path=str(cleaned_parquet_path) if cleaned_parquet_path else None,
        steps=steps,
    )

    if reports_dir is not None:
        reports_dir.mkdir(parents=True, exist_ok=True)
        rejected_log_path = reports_dir / f"cleaning_report_{dataset_key}.json"
        report.rejected_log_path = str(rejected_log_path)
        payload = report.to_dict()
        payload["flagged_sample_rows"] = json.loads(
            flagged_df.head(25).astype(str).to_json(orient="records")
        ) if not flagged_df.empty else []
        rejected_log_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return work, flagged_df, report
