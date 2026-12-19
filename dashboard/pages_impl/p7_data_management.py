"""Page 7: Data Management, Upload Profiling & Reports Export Center."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from backend.services.finops_service import get_data_quality_payload, handle_billing_upload
from data_engineering.cleaning.cleaner import clean_billing_dataframe
from data_engineering.ingestion.base_ingestor import DEFAULT_LEDGER_PATH, read_parquet_safely
from data_engineering.ingestion.dataset_registry import PROCESSED_DATA_DIR, RAW_DATA_DIR
from reporting.exporter import export_report_bytes


def render(dataset: str) -> None:
    st.header("Data Management, Validation & Exports")
    st.caption("Source dataset provenance, file validation, interactive upload cleaning, and CSV/Excel report downloads.")

    # 1. Interactive Upload & Cleaning
    st.subheader("Upload & Validate Billing File (.csv, .csv.gz, .parquet)")
    uploaded = st.file_uploader(
        "Choose a cloud billing file (raw uploads are preserved read-only and profiled automatically)",
        type=["csv", "gz", "parquet"],
    )
    if uploaded is not None and st.button("Validate & Clean Uploaded File", type="primary"):
        try:
            raw_bytes = uploaded.getvalue()
            if uploaded.name.lower().endswith(".parquet"):
                stage_dir = PROCESSED_DATA_DIR / "uploads"
                stage_dir.mkdir(parents=True, exist_ok=True)
                tmp_pq = stage_dir / Path(uploaded.name).name
                tmp_pq.write_bytes(raw_bytes)
                loaded = read_parquet_safely(tmp_pq, allowed_root=stage_dir)
                cleaned_df, flagged_df, clean_rep = clean_billing_dataframe(
                    loaded.dataframe, dataset_key=tmp_pq.stem, processed_dir=stage_dir
                )
                st.success(
                    f"Parquet validated & cleaned: {clean_rep.input_rows:,} rows | "
                    f"Duplicates={clean_rep.exact_duplicate_rows_detected} | "
                    f"Preserved negative rows={clean_rep.preserved_negative_cost_rows}"
                )
                st.json(clean_rep.to_dict())
            else:
                res = handle_billing_upload(uploaded.name, raw_bytes)
                st.success(
                    f"Uploaded '{res['original_filename']}' | Format: `{res['detected_format']}` | "
                    f"Rows: {res['row_count']:,} | Columns: {res['column_count']} | "
                    f"Status: `{res['processing_status']}`"
                )
                col_a, col_b, col_c = st.columns(3)
                col_a.metric("Full-Row Duplicates", res["full_row_duplicates"])
                col_b.metric("FOCUS 1.0 Compatible", "Yes" if res["focus_compatibility"]["is_directly_focus_compatible"] else "Needs Mapping")
                col_c.metric("Flagged Audit Rows", res["focus_compatibility"]["flagged_focus_rows"])
                miss_df = pd.DataFrame(
                    [
                        {
                            "Column": c,
                            "Data Type": res["dtypes"].get(c),
                            "Missing Rows": res["missing_values"].get(c, 0),
                            "Missing %": res["missing_percentages"].get(c, 0.0),
                        }
                        for c in res["columns"]
                    ]
                )
                st.dataframe(miss_df, use_container_width=True, hide_index=True)
        except Exception as exc:
            st.error(f"Upload validation failed: {exc}")

    st.divider()

    # 2. Registered Datasets & Source Details
    st.subheader("Registered Datasets & Data Quality Status")
    dq = get_data_quality_payload()
    ds_rows = []
    for key, prof in dq["datasets"].items():
        prov = prof["provenance"]
        shape = prof["shape"]
        integ = prof["integrity"]
        perf = prof["performance"]
        ds_rows.append(
            {
                "Dataset Key": key,
                "Classification": prov["classification"],
                "Format": "GZIP CSV" if prov.get("compression") == "gzip" else "CSV",
                "Rows": shape["row_count"],
                "Columns": shape["column_count"],
                "Duplicates": integ["full_row_duplicates"],
                "Validation": "PASS" if integ["validation_passed"] else "FAIL",
                "Ingestion (s)": perf["ingestion_seconds"],
                "Source URL": prov["source_url"],
            }
        )
    st.dataframe(pd.DataFrame(ds_rows), use_container_width=True, hide_index=True)

    manifest_path = RAW_DATA_DIR / "download_manifest.json"
    if manifest_path.exists():
        with st.expander("Automatic Discovery & Download Manifest"):
            st.json(json.loads(manifest_path.read_text(encoding="utf-8")))

    if DEFAULT_LEDGER_PATH.exists():
        with st.expander("Ingestion & Processing History Ledger (`logs/ingestion_ledger.jsonl`)"):
            ledger_rows = [
                json.loads(line)
                for line in DEFAULT_LEDGER_PATH.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            if ledger_rows:
                st.dataframe(pd.DataFrame(ledger_rows), use_container_width=True, hide_index=True)

    st.divider()

    # 3. Reports & Data Export Center (CSV + Excel) — generated on demand for instant page load
    st.subheader("Download Reports & Datasets (CSV & Excel .xlsx)")
    export_options = {
        "Daily Cost Report": "daily_cost",
        "Monthly Cost Report": "monthly_cost",
        "Unit Economics Report": "unit_economics",
        "Cost Allocation Report": "cost_allocation",
        "Anomaly Detection Report": "anomalies",
        "Data Quality Report": "data_quality",
        "Cleaned Billing Data (Top 25K rows)": "cleaned_billing",
        "Standardized FOCUS 1.0 Data (Top 25K rows)": "standardized_focus",
    }
    c_sel, c_fmt = st.columns([2, 1])
    chosen_label = c_sel.selectbox("Select Report or Dataset to Export", list(export_options.keys()))
    chosen_fmt = c_fmt.radio("Export Format", ["csv", "xlsx"], horizontal=True, format_func=lambda x: x.upper())
    export_key = export_options[chosen_label]

    if st.button("Generate Export File", type="primary"):
        try:
            with st.spinner(f"Generating {chosen_label} ({chosen_fmt.upper()})..."):
                data_bytes, mime_type, fname = export_report_bytes(export_key, fmt=chosen_fmt, dataset=dataset)
            st.download_button(
                f"Download {fname}",
                data=data_bytes,
                file_name=fname,
                mime=mime_type,
                key=f"dl_{export_key}_{chosen_fmt}_{dataset}",
            )
        except Exception as exc:
            st.error(f"Export failed: {exc}")
