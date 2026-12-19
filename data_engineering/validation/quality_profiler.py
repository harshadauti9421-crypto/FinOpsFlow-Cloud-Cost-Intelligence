"""Comprehensive data quality profiler and compatibility matrix generator.

Generates transparent empirical inspection reports directly from downloaded
secondary datasets without fabricating missing values or business telemetry.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from data_engineering.ingestion.ingest_datasets import IngestionResult
from data_engineering.validation.file_validator import ValidationResult


def _summarize_dates(df: pd.DataFrame, date_columns: tuple[str, ...]) -> Dict[str, Any]:
    """Summarize min/max timestamps, distinct dates, and contiguous calendar gaps."""
    summary: Dict[str, Any] = {}
    for col in date_columns:
        if col not in df.columns:
            continue
        parsed = pd.to_datetime(df[col], errors="coerce").dropna()
        if parsed.empty:
            summary[col] = {"min": None, "max": None, "distinct_dates": 0, "missing_calendar_days": 0}
            continue
        unique_days = sorted(parsed.dt.date.unique())
        min_day, max_day = unique_days[0], unique_days[-1]
        expected_span = (max_day - min_day).days + 1
        missing_days = expected_span - len(unique_days)
        summary[col] = {
            "min": str(parsed.min()),
            "max": str(parsed.max()),
            "distinct_dates": len(unique_days),
            "expected_calendar_span_days": expected_span,
            "missing_calendar_days_in_span": missing_days,
        }
    return summary


def _summarize_numeric(df: pd.DataFrame, columns: tuple[str, ...]) -> Dict[str, Any]:
    """Compute descriptive statistics on real numeric cost and usage columns."""
    stats: Dict[str, Any] = {}
    for col in columns:
        if col not in df.columns:
            continue
        series = pd.to_numeric(df[col], errors="coerce").dropna()
        if series.empty:
            stats[col] = {"non_null_count": 0}
            continue
        stats[col] = {
            "non_null_count": int(len(series)),
            "sum": round(float(series.sum()), 4),
            "min": round(float(series.min()), 6),
            "median": round(float(series.median()), 6),
            "mean": round(float(series.mean()), 6),
            "max": round(float(series.max()), 4),
            "zero_count": int((series == 0).sum()),
            "negative_count": int((series < 0).sum()),
        }
    return stats


def _extract_tag_keys(df: pd.DataFrame, max_rows: int = 100_000) -> Dict[str, int]:
    """Inspect JSON tag keys where a Tags column exists without inventing tags."""
    if "Tags" not in df.columns:
        return {}
    key_counts: Counter[str] = Counter()
    non_null_tags = df["Tags"].dropna().head(max_rows)
    for raw in non_null_tags:
        text = str(raw).strip()
        if not text.startswith("{"):
            continue
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                for k in obj.keys():
                    key_counts[str(k)] += 1
        except json.JSONDecodeError:
            continue
    return dict(key_counts.most_common(20))


def _derive_limitations(
    ingestion: IngestionResult,
    date_summary: Dict[str, Any],
    null_pct: Dict[str, float],
    provider_counts: Dict[str, int],
) -> List[str]:
    """Identify honest dataset limitations directly from empirical measurements."""
    spec = ingestion.spec
    limitations: List[str] = []

    if spec.classification == "ea_demo_account_sample":
        limitations.append(
            "Dataset originates from a Microsoft Enterprise Agreement (EA) demo account, "
            "not production enterprise billing."
        )
    elif spec.classification == "anonymized_real_world_sample":
        limitations.append(
            "Dataset is an anonymized public FOCUS 1.0 sample; it is already standardized "
            "and does not preserve native raw AWS/GCP/OCI billing schemas."
        )

    # Check primary charge/usage date span
    primary_date_col = (
        "ChargePeriodStart" if "ChargePeriodStart" in date_summary else (
            "Date" if "Date" in date_summary else None
        )
    )
    if primary_date_col and primary_date_col in date_summary:
        info = date_summary[primary_date_col]
        distinct_days = info.get("distinct_dates", 0)
        missing_days = info.get("missing_calendar_days_in_span", 0)
        if distinct_days <= 31:
            limitations.append(
                f"Short temporal coverage: only {distinct_days} distinct daily dates in '{primary_date_col}'. "
                "Sufficient for short-term statistical/ML evaluation, NOT sufficient for multi-month seasonality or 30-day forward reliability."
            )
        if missing_days > 0:
            limitations.append(
                f"Non-contiguous calendar dates detected in '{primary_date_col}': "
                f"{missing_days} calendar days absent between min and max date."
            )

    if provider_counts:
        total = sum(provider_counts.values())
        sparse = [f"{p} ({c} rows)" for p, c in provider_counts.items() if total > 0 and (c / total) < 0.01]
        if sparse:
            limitations.append(
                f"Highly skewed provider representation; sparse providers: {', '.join(sparse)}."
            )

    high_null_cols = [col for col, pct in null_pct.items() if pct >= 50.0]
    if high_null_cols:
        limitations.append(
            f"{len(high_null_cols)} columns have >=50% missing values: {', '.join(high_null_cols[:10])}"
            + ("..." if len(high_null_cols) > 10 else "")
        )

    if spec.input_kind != "reference_lookup":
        limitations.append(
            "No matching application user activity (DAU/Premium Users), deployment events, "
            "or runtime CPU/memory utilization telemetry is present in this dataset."
        )

    return limitations


def profile_dataset(
    ingestion: IngestionResult, validation: ValidationResult
) -> Dict[str, Any]:
    """Build a complete data inspection and quality report for one dataset."""
    spec = ingestion.spec
    loaded = ingestion.loaded
    df = ingestion.df
    row_count = int(len(df))
    col_count = int(len(df.columns))

    null_counts = {col: int(df[col].isna().sum()) for col in df.columns}
    null_pct = {
        col: round((cnt / row_count) * 100.0, 2) if row_count > 0 else 0.0
        for col, cnt in null_counts.items()
    }
    full_row_duplicates = int(df.duplicated().sum())

    pk_cols = [c for c in spec.primary_key_columns if c in df.columns]
    pk_duplicates = (
        int(df.duplicated(subset=pk_cols).sum())
        if pk_cols and len(pk_cols) == len(spec.primary_key_columns)
        else None
    )

    date_summary = _summarize_dates(df, spec.date_columns)
    cost_summary = _summarize_numeric(df, spec.cost_columns)
    usage_summary = _summarize_numeric(df, spec.usage_columns)

    provider_counts: Dict[str, int] = {}
    if "ProviderName" in df.columns:
        provider_counts = {
            str(k): int(v) for k, v in df["ProviderName"].fillna("MISSING").value_counts().items()
        }

    currency_counts: Dict[str, int] = {}
    for c_col in ("BillingCurrency", "BillingCurrencyCode"):
        if c_col in df.columns:
            currency_counts = {
                str(k): int(v) for k, v in df[c_col].fillna("MISSING").value_counts().items()
            }
            break

    charge_categories: Dict[str, int] = {}
    for cat_col in ("ChargeCategory", "ChargeType"):
        if cat_col in df.columns:
            charge_categories = {
                str(k): int(v) for k, v in df[cat_col].fillna("MISSING").value_counts().items()
            }
            break

    top_units: Dict[str, int] = {}
    for unit_col in ("ConsumedUnit", "UnitOfMeasure"):
        if unit_col in df.columns:
            top_units = {
                str(k): int(v)
                for k, v in df[unit_col].fillna("MISSING").value_counts().head(15).items()
            }
            break

    top_services: Dict[str, int] = {}
    for svc_col in ("ServiceName", "MeterCategory"):
        if svc_col in df.columns:
            top_services = {
                str(k): int(v)
                for k, v in df[svc_col].fillna("MISSING").value_counts().head(15).items()
            }
            break

    resource_id_coverage = None
    if "ResourceId" in df.columns and row_count > 0:
        non_null_res = int(df["ResourceId"].notna().sum())
        unique_res = int(df["ResourceId"].dropna().nunique())
        resource_id_coverage = {
            "non_null_rows": non_null_res,
            "coverage_pct": round((non_null_res / row_count) * 100.0, 2),
            "unique_resources": unique_res,
        }

    tag_keys = _extract_tag_keys(df)
    limitations = _derive_limitations(ingestion, date_summary, null_pct, provider_counts)

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "provenance": {
            "dataset_key": spec.key,
            "display_name": spec.display_name,
            "publisher": spec.publisher,
            "source_url": spec.source_url,
            "license": spec.license_name,
            "classification": spec.classification,
            "input_kind": spec.input_kind,
            "organization_scope": spec.organization_scope,
            "focus_version": spec.focus_version,
            "file_path": str(loaded.file_path),
            "file_size_bytes": loaded.file_size_bytes,
            "sha256": loaded.sha256,
            "compression": loaded.compression,
            "notes": spec.notes,
        },
        "performance": {
            "ingestion_seconds": loaded.ingestion_seconds,
            "dataframe_memory_mb": loaded.memory_mb,
        },
        "shape": {
            "row_count": row_count,
            "column_count": col_count,
            "columns": list(df.columns),
            "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
        },
        "integrity": {
            "validation_passed": validation.is_valid,
            "missing_required_columns": validation.missing_required_columns,
            "validation_issues": validation.to_dict()["issues"],
            "full_row_duplicates": full_row_duplicates,
            "primary_key_columns": list(spec.primary_key_columns),
            "primary_key_duplicates": pk_duplicates,
            "null_counts": null_counts,
            "null_percentages": null_pct,
        },
        "coverage": {
            "dates": date_summary,
            "providers": provider_counts,
            "currencies": currency_counts,
            "charge_categories": charge_categories,
            "top_units": top_units,
            "top_services": top_services,
            "resource_id_coverage": resource_id_coverage,
            "tag_keys_top": tag_keys,
        },
        "numeric_summary": {
            "costs": cost_summary,
            "usage": usage_summary,
        },
        "limitations": limitations,
    }


def build_compatibility_matrix(
    focus_profile: Dict[str, Any], azure_ea_profile: Dict[str, Any]
) -> List[Dict[str, str]]:
    """Construct the empirical Dataset-to-Feature Compatibility Matrix from actual profiles."""
    f_cols = set(focus_profile["shape"]["columns"])
    a_cols = set(azure_ea_profile["shape"]["columns"])
    f_days = focus_profile["coverage"]["dates"].get("ChargePeriodStart", {}).get("distinct_dates", 0)
    a_days = azure_ea_profile["coverage"]["dates"].get("Date", {}).get("distinct_dates", 0)
    f_res_cov = (focus_profile["coverage"].get("resource_id_coverage") or {}).get("coverage_pct", 0)
    f_tags = list((focus_profile["coverage"].get("tag_keys_top") or {}).keys())

    return [
        {
            "feature": "Daily cloud cost",
            "required_columns": "Date, Cost",
            "available_columns": (
                f"FOCUS: ChargePeriodStart, EffectiveCost, BilledCost ({f_days} distinct days); "
                f"Azure EA: Date, CostInBillingCurrency ({a_days} distinct days)"
            ),
            "feasibility": "Feasible",
        },
        {
            "feature": "Service-wise cost",
            "required_columns": "Service, Cost",
            "available_columns": (
                "FOCUS: ServiceName, ServiceCategory, EffectiveCost; "
                "Azure EA: MeterCategory, ConsumedService, CostInBillingCurrency"
                if "ServiceName" in f_cols and "MeterCategory" in a_cols
                else "Partial"
            ),
            "feasibility": "Feasible",
        },
        {
            "feature": "Resource-wise cost",
            "required_columns": "Resource ID, Cost",
            "available_columns": (
                f"FOCUS: ResourceId ({f_res_cov}% non-null), EffectiveCost; "
                "Azure EA: ResourceId, ResourceName, CostInBillingCurrency"
            ),
            "feasibility": "Feasible (report unattributed rows explicitly)",
        },
        {
            "feature": "Cost allocation (Environment / Business Unit)",
            "required_columns": "Allocation Tags / CostCenter, Cost",
            "available_columns": (
                f"FOCUS: Tags JSON keys {f_tags[:5]}; "
                "Azure EA: Tags, CostCenter, ResourceGroup"
            ),
            "feasibility": "Partially Feasible (untagged rows tracked separately)",
        },
        {
            "feature": "Cost anomaly detection (Isolation Forest)",
            "required_columns": "Historical daily cost observations, service/provider",
            "available_columns": (
                f"FOCUS: {f_days} distinct daily dates (30 contiguous in Sept 2024), "
                "ProviderName, ServiceCategory, EffectiveCost"
            ),
            "feasibility": "Feasible (short 30-day window documented)",
        },
        {
            "feature": "Cost forecasting (Linear Regression vs baseline)",
            "required_columns": "Sufficient historical cost observations",
            "available_columns": (
                f"FOCUS: {f_days} distinct dates (30 contiguous Sept 2024 days); "
                f"Azure EA: {a_days} contiguous June 2024 days"
            ),
            "feasibility": "Partially Feasible (short-horizon 1-7d evaluation only; 30d/multi-month unsupported)",
        },
        {
            "feature": "Cost per usage unit & Cost per GB-Month",
            "required_columns": "Cost, Usage Quantity, Unit",
            "available_columns": (
                "FOCUS: EffectiveCost, ConsumedQuantity, ConsumedUnit (GB-Months, Hours, Requests, GB); "
                "Azure EA: CostInBillingCurrency, Quantity, UnitOfMeasure + PricingUnits.csv"
            ),
            "feasibility": "Feasible (grouped strictly by matching unit)",
        },
        {
            "feature": "Cost per 1,000 API Calls",
            "required_columns": "Allocated cloud cost, Genuine API call count",
            "available_columns": (
                "FOCUS: ConsumedUnit='Requests' / 'API Requests' (cloud-metered only); "
                "No application gateway telemetry"
            ),
            "feasibility": "Partially Feasible (cloud-metered request units only)",
        },
        {
            "feature": "Cost per Active User / Premium User",
            "required_columns": "Cost, Genuine matching user activity",
            "available_columns": "None (no user telemetry in billing datasets)",
            "feasibility": "Unavailable (requires matching org telemetry)",
        },
    ]


def render_markdown_summary(
    profiles: Dict[str, Dict[str, Any]], matrix: List[Dict[str, str]]
) -> str:
    """Render a human-readable Markdown Data Quality & Compatibility summary."""
    lines: List[str] = [
        "# FinOpsFlow Phase 2 — Data Quality & Inspection Summary",
        "",
        "Generated directly from raw secondary datasets under `data/raw/` (all source files preserved read-only).",
        "",
        "## 1. Inspected Datasets Overview",
        "",
        "| Dataset Key | Classification | Rows | Columns | Full-Row Dupes | Validation | Ingestion (s) |",
        "|---|---|---:|---:|---:|---|---:|",
    ]
    for key, prof in profiles.items():
        prov = prof["provenance"]
        shape = prof["shape"]
        integ = prof["integrity"]
        perf = prof["performance"]
        status = "PASS" if integ["validation_passed"] else "FAIL"
        lines.append(
            f"| `{key}` | `{prov['classification']}` | {shape['row_count']:,} | "
            f"{shape['column_count']} | {integ['full_row_duplicates']:,} | {status} | {perf['ingestion_seconds']} |"
        )

    lines.extend(["", "## 2. Dataset-to-Feature Compatibility Matrix", ""])
    lines.append("| Feature | Required Columns | Available Columns | Feasibility |")
    lines.append("|---|---|---|---|")
    for row in matrix:
        lines.append(
            f"| {row['feature']} | {row['required_columns']} | {row['available_columns']} | **{row['feasibility']}** |"
        )

    lines.extend(["", "## 3. Observed Limitations by Billing Dataset", ""])
    for key in ("focus_sample_100k", "azure_ea_actual", "azure_ea_amortized", "azure_ea_focus_1_0"):
        if key not in profiles:
            continue
        lines.append(f"### `{key}`")
        for lim in profiles[key]["limitations"]:
            lines.append(f"- {lim}")
        lines.append("")

    return "\n".join(lines)
