"""Multi-format report and dataset exporter (CSV and Excel .xlsx).

Supports exporting:
1. Cleaned billing data
2. Standardized FOCUS 1.0 data
3. Daily cost reports
4. Monthly cost reports
5. Unit economics reports (strict billing + clearly labelled demo telemetry)
6. Anomaly detection reports
7. Data quality reports
8. Cost allocation reports
"""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any, Dict, Tuple

import duckdb
import pandas as pd

from analytics.duckdb.queries import (
    DUCKDB_PATH,
    query_daily_spend,
    query_monthly_spend,
    resolve_scope,
)
from data_engineering.ingestion.dataset_registry import NORMALIZED_DATA_DIR, REPORTS_DIR
from models.anomaly_detection.detector import run_anomaly_detection


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialize a DataFrame to UTF-8 CSV bytes."""
    return df.to_csv(index=False).encode("utf-8")


def dataframe_to_excel_bytes(df: pd.DataFrame, sheet_name: str = "FinOpsFlow") -> bytes:
    """Serialize a DataFrame to an .xlsx workbook in memory."""
    buf = io.BytesIO()
    work = df.copy()
    # Excel does not support timezone-aware datetimes; strip tz if present
    for col in work.columns:
        if isinstance(work[col].dtype, pd.DatetimeTZDtype):
            work[col] = work[col].dt.tz_localize(None)
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        work.to_excel(writer, index=False, sheet_name=sheet_name[:31])
    return buf.getvalue()


def build_export_dataframe(
    export_type: str,
    dataset: str = "focus_sample_100k",
    row_limit: int = 50_000,
    db_path: Path = DUCKDB_PATH,
    normalized_dir: Path = NORMALIZED_DATA_DIR,
    reports_dir: Path = REPORTS_DIR,
) -> Tuple[pd.DataFrame, str]:
    """Build a structured DataFrame and base filename for any supported export_type."""
    scope = resolve_scope(dataset)
    ds_key = "focus_sample_100k" if scope == "focus_sandbox_multi_cloud_anonymized" else "azure_ea_demo"

    if export_type == "daily_cost":
        rows = query_daily_spend(ds_key, contiguous_only=False, db_path=db_path)["rows"]
        return pd.DataFrame(rows), f"finopsflow_daily_cost_{ds_key}"

    if export_type == "monthly_cost":
        rows = query_monthly_spend(ds_key, db_path=db_path)["rows"]
        return pd.DataFrame(rows), f"finopsflow_monthly_cost_{ds_key}"

    if export_type == "unit_economics":
        con = duckdb.connect(str(db_path), read_only=True)
        try:
            df = con.execute(
                "SELECT * FROM unit_economics WHERE dataset_scope = ? ORDER BY charge_date",
                [scope],
            ).df()
        finally:
            con.close()
        return df, f"finopsflow_unit_economics_{ds_key}"

    if export_type == "cost_allocation":
        con = duckdb.connect(str(db_path), read_only=True)
        try:
            df = con.execute(
                "SELECT * FROM cost_allocation WHERE dataset_scope = ? ORDER BY billed_cost DESC",
                [scope],
            ).df()
        finally:
            con.close()
        return df, f"finopsflow_cost_allocation_{ds_key}"

    if export_type == "anomalies":
        bundle_path = reports_dir / "phase6_ml_and_recommendations.json"
        if bundle_path.exists():
            bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
            anom = bundle.get(ds_key, {}).get("anomaly_detection") or run_anomaly_detection(ds_key, db_path=db_path)
        else:
            anom = run_anomaly_detection(ds_key, db_path=db_path)
        df = pd.DataFrame(anom.get("records", []))
        return df, f"finopsflow_anomalies_{ds_key}"

    if export_type == "data_quality":
        bundle_path = reports_dir / "phase2_quality_bundle.json"
        if not bundle_path.exists():
            raise FileNotFoundError("Phase 2 quality bundle not found.")
        bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
        rows = []
        for k, prof in bundle.get("datasets", {}).items():
            rows.append(
                {
                    "dataset_key": k,
                    "classification": prof["provenance"]["classification"],
                    "row_count": prof["shape"]["row_count"],
                    "column_count": prof["shape"]["column_count"],
                    "full_row_duplicates": prof["integrity"]["full_row_duplicates"],
                    "validation_passed": prof["integrity"]["validation_passed"],
                    "ingestion_seconds": prof["performance"]["ingestion_seconds"],
                    "memory_mb": prof["performance"]["dataframe_memory_mb"],
                    "limitations": " | ".join(prof.get("limitations", [])),
                }
            )
        return pd.DataFrame(rows), "finopsflow_data_quality_report"

    if export_type in {"cleaned_billing", "standardized_focus"}:
        pq_name = "focus_sample_100k.parquet" if ds_key == "focus_sample_100k" else "azure_ea_focus_1_0.parquet"
        pq_path = normalized_dir / pq_name
        if not pq_path.exists():
            raise FileNotFoundError(f"Parquet dataset not found: {pq_path}")
        df = pd.read_parquet(pq_path)
        if row_limit and len(df) > row_limit:
            df = df.head(row_limit)
        prefix = "cleaned_billing" if export_type == "cleaned_billing" else "standardized_focus"
        return df, f"finopsflow_{prefix}_{ds_key}"

    raise ValueError(
        f"Unsupported export_type '{export_type}'. Valid types: "
        "daily_cost, monthly_cost, unit_economics, cost_allocation, anomalies, "
        "data_quality, cleaned_billing, standardized_focus"
    )


def export_report_bytes(
    export_type: str,
    fmt: str = "csv",
    dataset: str = "focus_sample_100k",
    row_limit: int = 25_000,
) -> Tuple[bytes, str, str]:
    """Return (bytes, mime_type, filename) for CSV or Excel (.xlsx) export."""
    df, base_name = build_export_dataframe(export_type, dataset=dataset, row_limit=row_limit)
    fmt_lower = fmt.strip().lower()
    if fmt_lower == "csv":
        return dataframe_to_csv_bytes(df), "text/csv", f"{base_name}.csv"
    if fmt_lower in {"xlsx", "excel"}:
        return (
            dataframe_to_excel_bytes(df, sheet_name=export_type),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"{base_name}.xlsx",
        )
    raise ValueError("Unsupported export format. Use 'csv' or 'xlsx'.")
