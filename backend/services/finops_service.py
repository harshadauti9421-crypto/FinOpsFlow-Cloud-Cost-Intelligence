"""Service layer orchestrating analytics, unit economics, ML, What-If simulation,
downloadable reports, and safe uploads with host-path sanitization.
"""

from __future__ import annotations

import csv
import io
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import duckdb
import pandas as pd

from analytics.duckdb.queries import (
    DUCKDB_PATH,
    get_overview_metrics,
    query_by_business_unit,
    query_by_charge_category,
    query_by_environment,
    query_by_provider,
    query_by_region,
    query_by_resource,
    query_by_service,
    query_daily_spend,
    query_monthly_spend,
    resolve_scope,
)
from data_engineering.focus_normalization.focus_schema import (
    FOCUS_1_0_REQUIRED_COLUMNS,
    validate_focus_dataframe,
)
from data_engineering.focus_normalization.mapping_config import (
    AWS_CUR_TO_FOCUS_SPEC,
    AZURE_EA_MAPPING_RULES,
    FOCUS_PASSTHROUGH_RULES,
)
from data_engineering.ingestion.base_ingestor import read_csv_safely
from data_engineering.ingestion.dataset_registry import (
    PROCESSED_DATA_DIR,
    REPORTS_DIR,
    DatasetSourceSpec,
    get_dataset_spec,
)
from data_engineering.ingestion.ingest_datasets import IngestionResult
from data_engineering.validation.file_validator import validate_ingested_dataset
from data_engineering.validation.quality_profiler import profile_dataset
from models.anomaly_detection.detector import run_anomaly_detection
from models.forecasting.forecaster import run_cost_forecasting
from recommendations.engine import generate_recommendations
from unit_economics.engine import compute_unit_economics_summary


UPLOAD_STAGING_DIR = PROCESSED_DATA_DIR / "uploads"
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB safety cap
_UPLOAD_ID_RE = re.compile(r"^[a-f0-9]{12,32}$")


def _load_json_report(filename: str, reports_dir: Path = REPORTS_DIR) -> Dict[str, Any]:
    path = reports_dir / filename
    if not path.exists():
        raise FileNotFoundError(f"Report '{filename}' not found.")
    return json.loads(path.read_text(encoding="utf-8"))


def _sanitize_paths(obj: Any) -> Any:
    """Recursively replace local OS paths with file basenames only."""
    if isinstance(obj, dict):
        cleaned: Dict[str, Any] = {}
        for k, v in obj.items():
            if k in {"file_path", "parquet_path", "duckdb_path", "model_path"} and isinstance(v, str):
                cleaned[k] = Path(v).name
            else:
                cleaned[k] = _sanitize_paths(v)
        return cleaned
    if isinstance(obj, list):
        return [_sanitize_paths(item) for item in obj]
    return obj


def get_health_status() -> Dict[str, Any]:
    """Return service and DuckDB readiness."""
    return {
        "status": "ok",
        "service": "FinOpsFlow Cloud Cost Intelligence API",
        "focus_version": "1.0",
        "duckdb_ready": DUCKDB_PATH.exists(),
        "available_datasets": ["focus_sample_100k", "azure_ea_demo"],
    }


def list_available_datasets() -> List[Dict[str, Any]]:
    """Return provenance and coverage metadata for all supported dataset scopes."""
    items: List[Dict[str, Any]] = []
    for key in ("focus_sample_100k", "azure_ea_demo"):
        spec_key = "focus_sample_100k" if key == "focus_sample_100k" else "azure_ea_actual"
        spec = get_dataset_spec(spec_key)
        ov = get_overview_metrics(key)
        items.append(
            {
                "dataset_key": key,
                "display_name": (
                    spec.display_name
                    if key == "focus_sample_100k"
                    else "Microsoft Azure EA Demo (Actual + Amortized -> FOCUS 1.0)"
                ),
                "dataset_scope": ov["dataset_scope"],
                "publisher": spec.publisher,
                "source_url": spec.source_url,
                "license": spec.license_name,
                "classification": spec.classification,
                "date_range": f"{ov.get('start_date')} to {ov.get('end_date')} ({ov.get('distinct_days')} days)",
                "row_count": int(ov.get("total_line_items") or 0),
            }
        )
    return items


def get_overview_payload(
    dataset: str = "focus_sample_100k",
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    provider: Optional[str] = None,
    service_category: Optional[str] = None,
    environment: Optional[str] = None,
    business_unit: Optional[str] = None,
) -> Dict[str, Any]:
    """Build filtered Executive Overview KPI + top services/resources + filter options."""
    overview = get_overview_metrics(
        dataset=dataset,
        date_from=date_from,
        date_to=date_to,
        provider=provider,
        service_category=service_category,
        environment=environment,
        business_unit=business_unit,
    )
    providers = query_by_provider(
        dataset=dataset,
        date_from=date_from,
        date_to=date_to,
        provider=provider,
        service_category=service_category,
        environment=environment,
        business_unit=business_unit,
    )
    daily = query_daily_spend(
        dataset=dataset,
        contiguous_only=False,
        date_from=date_from,
        date_to=date_to,
        provider=provider,
        service_category=service_category,
        environment=environment,
        business_unit=business_unit,
    )
    top_services = query_by_service(
        dataset=dataset,
        limit=8,
        date_from=date_from,
        date_to=date_to,
        provider=provider,
        service_category=service_category,
        environment=environment,
        business_unit=business_unit,
    )
    top_resources = query_by_resource(
        dataset=dataset,
        limit=8,
        provider=provider,
        service_category=service_category,
        environment=environment,
        business_unit=business_unit,
    )
    charge_cats = query_by_charge_category(
        dataset=dataset,
        date_from=date_from,
        date_to=date_to,
        provider=provider,
        service_category=service_category,
        environment=environment,
        business_unit=business_unit,
    )
    # Unfiltered filter options for dropdowns
    all_providers = query_by_provider(dataset=dataset)
    all_envs = query_by_environment(dataset=dataset, limit=25)
    return {
        "dataset_key": dataset,
        "overview": overview,
        "providers": providers["rows"],
        "top_services": top_services["rows"],
        "top_resources": top_resources["rows"],
        "daily_trend": daily["rows"],
        "charge_categories": charge_cats["rows"],
        "available_filters": {
            "providers": [r["provider_name"] for r in all_providers["rows"]],
            "environments": [r["environment"] for r in all_envs["rows"]],
        },
    }


def get_cloud_spend_payload(
    dataset: str = "focus_sample_100k",
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    provider: Optional[str] = None,
    environment: Optional[str] = None,
    business_unit: Optional[str] = None,
    service_category: Optional[str] = None,
    limit: int = 20,
) -> Dict[str, Any]:
    """Build consistently filtered multi-dimensional Cloud Cost Explorer payload."""
    return {
        "dataset_key": dataset,
        "dataset_scope": resolve_scope(dataset),
        "by_provider": query_by_provider(
            dataset=dataset,
            date_from=date_from,
            date_to=date_to,
            provider=provider,
            service_category=service_category,
            environment=environment,
            business_unit=business_unit,
        )["rows"],
        "by_service": query_by_service(
            dataset=dataset,
            limit=limit,
            date_from=date_from,
            date_to=date_to,
            provider=provider,
            service_category=service_category,
            environment=environment,
            business_unit=business_unit,
        )["rows"],
        "by_resource": query_by_resource(
            dataset=dataset,
            limit=limit,
            provider=provider,
            service_category=service_category,
            environment=environment,
            business_unit=business_unit,
        )["rows"],
        "by_region": query_by_region(
            dataset=dataset,
            limit=limit,
            date_from=date_from,
            date_to=date_to,
            provider=provider,
            service_category=service_category,
            environment=environment,
            business_unit=business_unit,
        )["rows"],
        "by_environment": query_by_environment(
            dataset=dataset,
            limit=limit,
            date_from=date_from,
            date_to=date_to,
            provider=provider,
            service_category=service_category,
            environment=environment,
            business_unit=business_unit,
        )["rows"],
        "by_business_unit": query_by_business_unit(
            dataset=dataset,
            limit=limit,
            date_from=date_from,
            date_to=date_to,
            provider=provider,
            service_category=service_category,
            environment=environment,
            business_unit=business_unit,
        )["rows"],
        "daily": query_daily_spend(
            dataset=dataset,
            contiguous_only=False,
            date_from=date_from,
            date_to=date_to,
            provider=provider,
            service_category=service_category,
            environment=environment,
            business_unit=business_unit,
        )["rows"],
        "monthly": query_monthly_spend(
            dataset=dataset,
            date_from=date_from,
            date_to=date_to,
            provider=provider,
            service_category=service_category,
            environment=environment,
            business_unit=business_unit,
        )["rows"],
        "by_charge_category": query_by_charge_category(
            dataset=dataset,
            date_from=date_from,
            date_to=date_to,
            provider=provider,
            service_category=service_category,
            environment=environment,
            business_unit=business_unit,
        )["rows"],
    }


def get_unit_economics_payload(dataset: str = "focus_sample_100k") -> Dict[str, Any]:
    """Return calculated Unit Economics metrics and breakdowns."""
    return compute_unit_economics_summary(dataset=dataset)


def _get_phase6_cached_or_compute(dataset: str) -> Dict[str, Any]:
    scope = resolve_scope(dataset)
    key = "focus_sample_100k" if scope == "focus_sandbox_multi_cloud_anonymized" else "azure_ea_demo"
    bundle_path = REPORTS_DIR / "phase6_ml_and_recommendations.json"
    if bundle_path.exists():
        bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
        if key in bundle:
            return _sanitize_paths(bundle[key])

    anom = run_anomaly_detection(key)
    fcst = run_cost_forecasting(key)
    recs = generate_recommendations(key, anomaly_result=anom)
    return _sanitize_paths(
        {"anomaly_detection": anom, "cost_forecasting": fcst, "recommendations": recs}
    )


def get_anomalies_payload(dataset: str = "focus_sample_100k") -> Dict[str, Any]:
    """Return Isolation Forest + statistical anomaly detection results."""
    return _get_phase6_cached_or_compute(dataset)["anomaly_detection"]


def get_forecast_payload(dataset: str = "focus_sample_100k") -> Dict[str, Any]:
    """Return Linear Regression vs Historical Average evaluation and 7-day projection."""
    return _get_phase6_cached_or_compute(dataset)["cost_forecasting"]


def get_recommendations_payload(dataset: str = "focus_sample_100k") -> Dict[str, Any]:
    """Return rule-based FinOps optimization recommendations."""
    return _get_phase6_cached_or_compute(dataset)["recommendations"]


def get_data_quality_payload() -> Dict[str, Any]:
    """Return Phase 2 Data Quality reports, Compatibility Matrix, and Phase 4 SQL benchmarks."""
    bundle = _sanitize_paths(_load_json_report("phase2_quality_bundle.json"))
    sql_bench = _sanitize_paths(_load_json_report("phase4_sql_benchmark.json"))
    return {
        "datasets": bundle["datasets"],
        "compatibility_matrix": bundle["compatibility_matrix"],
        "sql_benchmarks": sql_bench,
    }


def get_focus_standardization_payload(dataset: str = "focus_sample_100k") -> Dict[str, Any]:
    """Return FOCUS 1.0 schema validation, mapping rules, and invalid record reports."""
    scope = resolve_scope(dataset)
    key = "focus_sample_100k" if scope == "focus_sandbox_multi_cloud_anonymized" else "azure_ea_demo"
    return {
        "dataset_key": key,
        "dataset_scope": scope,
        "focus_version": "1.0",
        "schema_validation": _sanitize_paths(_load_json_report(f"schema_validation_{key}.json")),
        "mapping_report": _sanitize_paths(_load_json_report(f"mapping_report_{key}.json")),
        "invalid_records": _sanitize_paths(_load_json_report(f"invalid_records_{key}.json")),
        "reference_rules": {
            "focus_passthrough_rules": FOCUS_PASSTHROUGH_RULES,
            "azure_ea_mapping_rules": AZURE_EA_MAPPING_RULES,
            "aws_cur_reference_mapping": AWS_CUR_TO_FOCUS_SPEC,
        },
    }


def handle_billing_upload(filename: str, content: bytes) -> Dict[str, Any]:
    """Safely validate, profile, and stage an uploaded .csv or .csv.gz billing file."""
    safe_name = Path(filename or "").name
    lower_name = safe_name.lower()
    if not safe_name or not (lower_name.endswith(".csv") or lower_name.endswith(".csv.gz")):
        raise ValueError("Only .csv and .csv.gz billing files are supported.")
    if len(content) == 0:
        raise ValueError("Uploaded file is empty (0 bytes).")
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError(f"Uploaded file exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit.")

    UPLOAD_STAGING_DIR.mkdir(parents=True, exist_ok=True)
    upload_id = uuid.uuid4().hex[:16]
    suffix = ".csv.gz" if lower_name.endswith(".csv.gz") else ".csv"
    staged_path = (UPLOAD_STAGING_DIR / f"{upload_id}{suffix}").resolve()
    staged_path.write_bytes(content)

    loaded = read_csv_safely(staged_path, allowed_root=UPLOAD_STAGING_DIR)
    df = loaded.dataframe
    cols = set(df.columns)

    if {"BilledCost", "EffectiveCost", "ChargePeriodStart", "ProviderName"}.issubset(cols):
        detected_format = "focus_sample_100k"
        spec = get_dataset_spec("focus_sample_100k")
    elif {"Date", "CostInBillingCurrency", "MeterCategory", "UnitOfMeasure"}.issubset(cols):
        detected_format = "azure_ea_actual"
        spec = get_dataset_spec("azure_ea_actual")
    else:
        detected_format = "unknown"
        spec = DatasetSourceSpec(
            key=f"upload_{upload_id}",
            display_name=safe_name,
            relative_path=staged_path.name,
            publisher="User Upload",
            source_url="local_upload",
            license_name="User Provided",
            classification="user_uploaded_csv",
            input_kind="unknown",
            organization_scope=f"upload_{upload_id}",
            focus_version=None,
            primary_key_columns=("Id",) if "Id" in cols else (),
            date_columns=tuple(c for c in ("ChargePeriodStart", "Date", "BillingPeriodStart") if c in cols),
            cost_columns=tuple(c for c in ("BilledCost", "EffectiveCost", "CostInBillingCurrency") if c in cols),
            usage_columns=tuple(c for c in ("ConsumedQuantity", "Quantity") if c in cols),
            notes="Custom uploaded CSV staged read-only for inspection.",
        )

    validation = validate_ingested_dataset(IngestionResult(spec=spec, loaded=loaded))
    profile = _sanitize_paths(profile_dataset(IngestionResult(spec=spec, loaded=loaded), validation))

    missing_focus_required = [c for c in FOCUS_1_0_REQUIRED_COLUMNS if c not in cols]
    focus_report, _ = validate_focus_dataframe(df, dataset_key=f"upload_{upload_id}")

    if detected_format == "unknown":
        is_valid = False
        issues = [
            {
                "severity": "error",
                "code": "UNRECOGNIZED_BILLING_SCHEMA",
                "column": None,
                "message": "Columns do not match FOCUS 1.0 or Microsoft Azure EA Cost Management schemas.",
                "affected_rows": int(len(df)),
            }
        ]
    else:
        is_valid = validation.is_valid
        issues = validation.to_dict()["issues"]

    response_payload = {
        "upload_id": upload_id,
        "original_filename": safe_name,
        "detected_format": detected_format,
        "processing_status": "validated" if is_valid else "validation_failed",
        "file_size_bytes": len(content),
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "columns": list(df.columns),
        "dtypes": profile["shape"]["dtypes"],
        "missing_values": profile["integrity"]["null_counts"],
        "missing_percentages": profile["integrity"]["null_percentages"],
        "full_row_duplicates": profile["integrity"]["full_row_duplicates"],
        "primary_key_duplicates": profile["integrity"]["primary_key_duplicates"],
        "date_coverage": profile["coverage"]["dates"],
        "focus_compatibility": {
            "focus_version": "1.0",
            "is_directly_focus_compatible": len(missing_focus_required) == 0,
            "missing_focus_required_columns": missing_focus_required,
            "flagged_focus_rows": focus_report.flagged_invalid_row_count,
            "conformance_notes": focus_report.conformance_notes,
        },
        "is_valid": is_valid,
        "validation_issues": issues,
    }

    report_path = (UPLOAD_STAGING_DIR / f"{upload_id}_report.json").resolve()
    report_path.write_text(json.dumps(response_payload, indent=2), encoding="utf-8")
    return response_payload


def export_upload_validation_report(upload_id: str, fmt: str = "json") -> tuple[str, str, str]:
    """Return (content, media_type, filename) for a staged upload's validation report."""
    if not _UPLOAD_ID_RE.match(upload_id):
        raise ValueError("Invalid upload_id format.")
    report_path = (UPLOAD_STAGING_DIR / f"{upload_id}_report.json").resolve()
    if not report_path.exists():
        raise FileNotFoundError(f"Validation report for upload '{upload_id}' not found.")
    data = json.loads(report_path.read_text(encoding="utf-8"))

    if fmt == "json":
        return json.dumps(data, indent=2), "application/json", f"upload_validation_{upload_id}.json"

    if fmt == "markdown":
        lines = [
            f"# FinOpsFlow Upload Validation Report ({data['original_filename']})",
            "",
            f"- **Upload ID:** `{data['upload_id']}`",
            f"- **Detected Format:** `{data['detected_format']}`",
            f"- **Processing Status:** `{data['processing_status']}`",
            f"- **Rows / Columns:** {data['row_count']:,} rows × {data['column_count']} columns",
            f"- **Full-Row Duplicates:** {data['full_row_duplicates']:,}",
            f"- **Primary-Key Duplicates:** {data['primary_key_duplicates']}",
            f"- **Direct FOCUS 1.0 Compatible:** {data['focus_compatibility']['is_directly_focus_compatible']}",
            "",
            "## Missing Value Summary",
            "| Column | Data Type | Missing Rows | Missing % |",
            "|---|---|---:|---:|",
        ]
        for col in data["columns"]:
            lines.append(
                f"| `{col}` | `{data['dtypes'].get(col)}` | {data['missing_values'].get(col, 0):,} | {data['missing_percentages'].get(col, 0.0)}% |"
            )
        return "\n".join(lines), "text/markdown; charset=utf-8", f"upload_validation_{upload_id}.md"

    raise ValueError("Unsupported report format. Use 'json' or 'markdown'.")


def process_normalization_request(
    upload_id: Optional[str] = None,
    dataset: Optional[str] = "focus_sample_100k",
) -> Dict[str, Any]:
    """Normalize a staged uploaded FOCUS CSV or summarize an existing normalized scope."""
    if upload_id:
        if not _UPLOAD_ID_RE.match(upload_id):
            raise ValueError("Invalid upload_id format.")
        matches = [
            p
            for p in UPLOAD_STAGING_DIR.glob(f"{upload_id}.csv*")
            if not p.name.endswith("_report.json")
        ]
        if not matches:
            raise FileNotFoundError(f"Staged upload '{upload_id}' not found.")
        staged_file = matches[0]
        loaded = read_csv_safely(staged_file, allowed_root=UPLOAD_STAGING_DIR)
        df = loaded.dataframe.copy()
        for dt_col in ("BillingPeriodStart", "BillingPeriodEnd", "ChargePeriodStart", "ChargePeriodEnd"):
            if dt_col in df.columns:
                df[dt_col] = pd.to_datetime(df[dt_col], errors="coerce")
        for num_col in ("BilledCost", "EffectiveCost", "ListCost", "ContractedCost"):
            if num_col in df.columns:
                df[num_col] = pd.to_numeric(df[num_col], errors="coerce")

        report, _ = validate_focus_dataframe(df, dataset_key=f"upload_{upload_id}")
        out_name = f"upload_{upload_id}.parquet"
        out_path = UPLOAD_STAGING_DIR / out_name
        df.to_parquet(out_path, engine="pyarrow", compression="snappy", index=False)
        return {
            "status": "normalized",
            "target_scope": f"upload_{upload_id}",
            "focus_version": "1.0",
            "row_count": int(len(df)),
            "column_count": int(len(df.columns)),
            "is_structurally_valid": report.is_structurally_valid,
            "flagged_invalid_rows": report.flagged_invalid_row_count,
            "cost_reconciliation": {
                "billed_cost_sum": round(float(df["BilledCost"].sum()), 4)
                if "BilledCost" in df.columns
                else None,
                "effective_cost_sum": round(float(df["EffectiveCost"].sum()), 4)
                if "EffectiveCost" in df.columns
                else None,
            },
            "artifact_name": out_name,
        }

    scope_key = (
        "focus_sample_100k"
        if resolve_scope(dataset) == "focus_sandbox_multi_cloud_anonymized"
        else "azure_ea_demo"
    )
    summary = _load_json_report("phase3_normalization_summary.json")["datasets"][scope_key]
    return {
        "status": "already_normalized",
        "target_scope": resolve_scope(scope_key),
        "focus_version": "1.0",
        "row_count": summary["row_count"],
        "column_count": summary["column_count"],
        "is_structurally_valid": summary["is_structurally_valid"],
        "flagged_invalid_rows": summary["flagged_invalid_rows"],
        "cost_reconciliation": summary["cost_reconciliation"],
        "artifact_name": Path(summary["parquet_path"]).name,
    }


def get_simulator_options(dataset: str = "focus_sample_100k") -> Dict[str, Any]:
    """Return genuine services and top resources eligible for hypothetical What-If simulation."""
    scope = resolve_scope(dataset)
    ov = get_overview_metrics(dataset=dataset)
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        services = con.execute(
            """
            SELECT
                service_name AS target_name,
                provider_name,
                ROUND(SUM(billed_cost), 4) AS billed_cost,
                ROUND(SUM(effective_cost), 4) AS effective_cost
            FROM mart_cloud_spend
            WHERE dataset_scope = ?
            GROUP BY 1, 2
            HAVING SUM(billed_cost) > 0
            ORDER BY billed_cost DESC
            LIMIT 40
            """,
            [scope],
        ).fetchall()

        resources = con.execute(
            """
            SELECT
                resource_id AS target_name,
                provider_name,
                service_name,
                ROUND(billed_cost, 4) AS billed_cost,
                ROUND(effective_cost, 4) AS effective_cost
            FROM mart_resource_spend
            WHERE dataset_scope = ?
              AND has_resource_id = TRUE
              AND billed_cost > 0
            ORDER BY billed_cost DESC
            LIMIT 40
            """,
            [scope],
        ).fetchall()
    finally:
        con.close()

    return {
        "dataset_scope": scope,
        "total_billed_cost": ov.get("total_billed_cost", 0.0),
        "total_effective_cost": ov.get("total_effective_cost", 0.0),
        "services": [
            {
                "target_name": r[0],
                "provider_name": r[1],
                "billed_cost": float(r[2]),
                "effective_cost": float(r[3]),
            }
            for r in services
        ],
        "resources": [
            {
                "target_name": r[0],
                "provider_name": r[1],
                "service_name": r[2],
                "billed_cost": float(r[3]),
                "effective_cost": float(r[4]),
            }
            for r in resources
        ],
    }


def run_what_if_simulation(
    dataset: str,
    target_type: str,
    target_name: str,
    reduction_pct: float,
    cost_basis: str = "billed_cost",
) -> Dict[str, Any]:
    """Compute a strictly read-only hypothetical cost reduction scenario from DuckDB."""
    scope = resolve_scope(dataset)
    if cost_basis not in {"billed_cost", "effective_cost"}:
        raise ValueError("cost_basis must be 'billed_cost' or 'effective_cost'.")
    col_expr = "billed_cost" if cost_basis == "billed_cost" else "effective_cost"

    ov = get_overview_metrics(dataset=dataset)
    total_scope_cost = float(
        ov["total_billed_cost"] if cost_basis == "billed_cost" else ov["total_effective_cost"]
    )

    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        if target_type == "service":
            row = con.execute(
                f"""
                SELECT COALESCE(SUM({col_expr}), 0.0), COUNT(*)
                FROM mart_cloud_spend
                WHERE dataset_scope = ? AND service_name = ?
                """,
                [scope, target_name],
            ).fetchone()
        elif target_type == "resource":
            row = con.execute(
                f"""
                SELECT COALESCE(SUM({col_expr}), 0.0), COUNT(*)
                FROM mart_resource_spend
                WHERE dataset_scope = ? AND resource_id = ? AND has_resource_id = TRUE
                """,
                [scope, target_name],
            ).fetchone()
        else:
            raise ValueError("target_type must be 'service' or 'resource'.")
    finally:
        con.close()

    if not row or int(row[1]) == 0:
        raise FileNotFoundError(
            f"{target_type.title()} '{target_name}' was not found in dataset scope '{scope}'."
        )

    orig_target = round(float(row[0]), 4)
    delta = round(orig_target * (reduction_pct / 100.0), 4)
    reduced_target = round(orig_target - delta, 4)
    reduced_total = round(total_scope_cost - delta, 4)
    total_pct_change = (
        round((-delta / total_scope_cost) * 100.0, 2) if abs(total_scope_cost) > 1e-9 else 0.0
    )

    return {
        "dataset_scope": scope,
        "target_type": target_type,
        "target_name": target_name,
        "cost_basis": cost_basis,
        "reduction_pct": round(float(reduction_pct), 2),
        "original_expenditure": orig_target,
        "hypothetical_reduced_expenditure": reduced_target,
        "estimated_difference": round(-delta, 4),
        "target_percentage_change": round(-float(reduction_pct), 2),
        "original_total_scope_expenditure": round(total_scope_cost, 4),
        "hypothetical_total_scope_expenditure": reduced_total,
        "total_scope_percentage_change": total_pct_change,
        "is_hypothetical": True,
        "disclaimer": (
            "Hypothetical scenario only — computed read-only from existing DuckDB expenditure. "
            "Original billing records are unchanged and savings are not guaranteed."
        ),
    }


def build_analytical_report_payload(dataset: str = "focus_sample_100k") -> Dict[str, Any]:
    """Assemble a complete analytical summary from real DuckDB, Quality, ML, and Recommendation data."""
    scope = resolve_scope(dataset)
    key = "focus_sample_100k" if scope == "focus_sandbox_multi_cloud_anonymized" else "azure_ea_demo"
    ov = get_overview_metrics(dataset=key)
    providers = query_by_provider(dataset=key)["rows"]
    services = query_by_service(dataset=key, limit=15)["rows"]
    ue = get_unit_economics_payload(dataset=key)
    anomalies = get_anomalies_payload(dataset=key)
    forecast = get_forecast_payload(dataset=key)
    recs = get_recommendations_payload(dataset=key)
    dq = get_data_quality_payload()
    ds_dq_key = "focus_sample_100k" if key == "focus_sample_100k" else "azure_ea_actual"

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_key": key,
        "dataset_scope": scope,
        "expenditure_summary": ov,
        "provider_analysis": providers,
        "top_services": services,
        "unit_economics_summary": ue["metrics"],
        "data_quality_summary": dq["datasets"].get(ds_dq_key, {}),
        "anomaly_findings": {
            "observation_count": anomalies.get("observation_count"),
            "anomaly_count": anomalies.get("anomaly_count"),
            "statistical_baselines": anomalies.get("statistical_baselines"),
            "flagged_days": [r for r in anomalies.get("records", []) if r.get("is_anomaly")],
        },
        "forecasting_results": {
            "contiguous_days_available": forecast.get("contiguous_days_available"),
            "primary_net_billed_evaluation": forecast.get("primary_net_billed", {}).get("evaluation"),
            "companion_gross_usage_evaluation": forecast.get("companion_gross_usage", {}).get("evaluation"),
            "thirty_day_forecast": forecast.get("thirty_day_forecast"),
        },
        "optimization_recommendations": recs.get("recommendations", []),
    }


def export_analytical_report(dataset: str = "focus_sample_100k", fmt: str = "json") -> tuple[str, str, str]:
    """Export analytical report in JSON, Markdown, or CSV format."""
    payload = build_analytical_report_payload(dataset=dataset)
    key = payload["dataset_key"]

    if fmt == "json":
        return json.dumps(payload, indent=2), "application/json", f"finopsflow_report_{key}.json"

    if fmt == "markdown":
        ov = payload["expenditure_summary"]
        lines = [
            f"# FinOpsFlow Analytical Report — `{key}`",
            f"Generated: {payload['generated_at_utc']} | Scope: `{payload['dataset_scope']}`",
            "",
            "## 1. Expenditure Summary",
            f"- **Date Range:** {ov.get('start_date')} to {ov.get('end_date')} ({ov.get('distinct_days')} days)",
            f"- **Line Items:** {ov.get('total_line_items'):,}",
            f"- **Total BilledCost:** ${ov.get('total_billed_cost'):,.4f}",
            f"- **Total EffectiveCost:** ${ov.get('total_effective_cost'):,.4f}",
            f"- **Attributed Resources:** {ov.get('distinct_attributed_resources'):,}",
            "",
            "## 2. Provider Analysis",
            "| Provider | Line Items | BilledCost | EffectiveCost |",
            "|---|---:|---:|---:|",
        ]
        for p in payload["provider_analysis"]:
            lines.append(
                f"| {p['provider_name']} | {p['line_items']:,} | ${p['billed_cost']:,.4f} | ${p['effective_cost']:,.4f} |"
            )
        lines.extend(["", "## 3. Top Services", "| Service | Provider | BilledCost |", "|---|---|---:|"])
        for s in payload["top_services"]:
            lines.append(f"| {s['service_name']} | {s['provider_name']} | ${s['billed_cost']:,.4f} |")
        lines.extend(["", "## 4. Anomaly Findings"])
        for a in payload["anomaly_findings"]["flagged_days"]:
            lines.append(
                f"- **{a['charge_date']}**: ${a['actual_expenditure']:,.2f} ({a['affected_provider']} / {a['affected_service']}) — {a['explanation']}"
            )
        lines.extend(["", "## 5. Optimization Recommendations"])
        for r in payload["optimization_recommendations"]:
            lines.append(f"- **{r['id']} ({r['category']})**: {r['problem_identified']} Action: {r['recommended_action']}")
        return "\n".join(lines), "text/markdown; charset=utf-8", f"finopsflow_report_{key}.md"

    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["section", "dimension", "detail", "billed_cost", "effective_cost", "notes"])
        ov = payload["expenditure_summary"]
        writer.writerow(
            [
                "overview",
                payload["dataset_scope"],
                f"{ov.get('start_date')} to {ov.get('end_date')}",
                ov.get("total_billed_cost"),
                ov.get("total_effective_cost"),
                f"{ov.get('total_line_items')} line items",
            ]
        )
        for p in payload["provider_analysis"]:
            writer.writerow(
                ["provider", p["provider_name"], f"{p['line_items']} items", p["billed_cost"], p["effective_cost"], ""]
            )
        for s in payload["top_services"]:
            writer.writerow(
                ["service", s["service_name"], s["provider_name"], s["billed_cost"], s["effective_cost"], s["service_category"]]
            )
        for a in payload["anomaly_findings"]["flagged_days"]:
            writer.writerow(
                ["anomaly", a["charge_date"], a.get("affected_service"), a["actual_expenditure"], "", a["explanation"]]
            )
        for r in payload["optimization_recommendations"]:
            writer.writerow(
                ["recommendation", r["id"], r["category"], r["current_expenditure"], "", r["problem_identified"]]
            )
        return buf.getvalue(), "text/csv; charset=utf-8", f"finopsflow_report_{key}.csv"

    raise ValueError("Unsupported format. Use 'json', 'markdown', or 'csv'.")
