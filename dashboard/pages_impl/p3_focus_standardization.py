"""Page 7 (FOCUS Data Quality): FOCUS 1.0 Conformance, Validation & Mapping Audit."""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from analytics.duckdb.queries import query_by_provider
from backend.services.finops_service import (
    get_data_quality_payload,
    get_focus_standardization_payload,
)
from data_engineering.ingestion.dataset_registry import REPORTS_DIR
from utils.currency import format_currency


def render(dataset: str, currency: str) -> None:
    st.header("FOCUS 1.0 Data Quality & Standardization Audit")
    st.caption(
        "Dataset validation status, missing values, duplicate records, schema conformance, "
        "field mappings, and preserved audit rows."
    )

    focus_payload = get_focus_standardization_payload(dataset)
    focus_sample_val = get_focus_standardization_payload("focus_sample_100k")["schema_validation"]
    azure_val = get_focus_standardization_payload("azure_ea_demo")["schema_validation"]

    val = focus_payload["schema_validation"]
    map_rep = focus_payload["mapping_report"]
    inv = focus_payload["invalid_records"]
    recon = map_rep.get("cost_reconciliation", {})

    # Dynamically query DuckDB provider row counts (no hardcoded values)
    focus_provs = {r["provider_name"]: int(r["line_items"]) for r in query_by_provider("focus_sample_100k")["rows"]}
    az_provs = {r["provider_name"]: int(r["line_items"]) for r in query_by_provider("azure_ea_demo")["rows"]}

    total_processed = int(focus_sample_val["row_count"]) + int(azure_val["row_count"])
    aws_standardized = focus_provs.get("AWS", 0)
    azure_standardized = focus_provs.get("Microsoft", 0) + az_provs.get("Microsoft", 0)
    flagged_rows = int(inv.get("flagged_count") or 0)
    success_rows = int(val["row_count"]) - flagged_rows

    dq = get_data_quality_payload()
    ds_key = "focus_sample_100k" if dataset == "focus_sample_100k" else "azure_ea_actual"
    ds_dq = dq["datasets"].get(ds_key, {})
    full_dupes = int(ds_dq.get("integrity", {}).get("full_row_duplicates", 0))

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Total Rows (All Scopes)", f"{total_processed:,}")
    c2.metric("AWS Records", f"{aws_standardized:,}")
    c3.metric("Azure Records", f"{azure_standardized:,}")
    c4.metric("Clean Rows (Active)", f"{success_rows:,}")
    c5.metric("Flagged Audit Rows", f"{flagged_rows:,}")
    c6.metric("Full-Row Duplicates", f"{full_dupes:,}")

    st.success(
        f"Active Scope `{focus_payload['dataset_scope']}` — FOCUS v{focus_payload['focus_version']} | "
        f"Structural Validation: **{'PASS' if val['is_structurally_valid'] else 'FAILED'}** | "
        f"Reconciled Billed Total: **{format_currency(recon.get('billed_cost_sum') or recon.get('mapped_billed_cost_sum'), currency, 4)}**"
    )

    filter_audit_path = REPORTS_DIR / "provider_filter_audit.json"
    if filter_audit_path.exists():
        fa = json.loads(filter_audit_path.read_text(encoding="utf-8"))
        st.info(
            f"**MVP Provider Filter Audit (`{fa.get('source_file')}`):** "
            f"{fa['total_rows_before_filter']:,} raw rows -> "
            f"**{fa['mvp_filtered_rows_total']:,} AWS + Microsoft Azure rows** "
            f"(AWS: {fa['aws_rows']:,}, Azure: {fa['azure_rows']:,}; "
            f"excluded {fa['excluded_rows_total']:,} non-MVP rows: {fa['excluded_providers']})."
        )

    if recon.get("official_billed_cost_sum") is not None:
        st.subheader("Azure EA Native -> FOCUS 1.0 Ground-Truth Reconciliation")
        r1, r2, r3, r4 = st.columns(4)
        r1.metric("Mapped vs Official Rows", f"{recon['mapped_row_count']:,} / {recon['official_microsoft_focus_row_count']:,}")
        r2.metric("BilledCost Diff", f"${recon['billed_cost_diff']:.4f}")
        r3.metric("EffectiveCost Diff", f"${recon['effective_cost_diff']:.4f}")
        r4.metric("Mapped EffectiveCost", format_currency(recon["mapped_effective_cost_sum"], currency, 4))

    tab_missing, tab_rules, tab_inv, tab_aws = st.tabs(
        ["Missing Values & Schema", "Applied Mapping Rules", "Flagged / Invalid Records", "Raw AWS CUR Demo Audit"]
    )

    with tab_missing:
        st.write(f"**Missing Required FOCUS Columns:** {val.get('missing_required_columns') or 'None (0)'}")
        st.write(f"**Period Order Violations:** {val.get('period_order_violations', 0)}")
        null_counts = ds_dq.get("integrity", {}).get("null_counts", {})
        null_pct = ds_dq.get("integrity", {}).get("null_percentages", {})
        dtypes = ds_dq.get("shape", {}).get("dtypes", {})
        rows = [
            {
                "Column": col,
                "Type": dtypes.get(col, "string"),
                "Missing Count": null_counts.get(col, 0),
                "Missing %": null_pct.get(col, 0.0),
            }
            for col in ds_dq.get("shape", {}).get("columns", [])
            if null_counts.get(col, 0) > 0
        ]
        if rows:
            st.dataframe(pd.DataFrame(rows).sort_values("Missing %", ascending=False), use_container_width=True, hide_index=True)
        else:
            st.info("Zero missing values detected.")

    with tab_rules:
        st.dataframe(pd.DataFrame(map_rep.get("rules_applied", [])), use_container_width=True, hide_index=True)

    with tab_inv:
        st.write("**Flagged Issue Counts (rows preserved for financial audit):**", inv.get("reason_counts", {}))
        for note in val.get("conformance_notes", []):
            st.write(f"- {note}")
        if inv.get("sample_rows"):
            st.dataframe(pd.DataFrame(inv["sample_rows"]), use_container_width=True, hide_index=True)

    with tab_aws:
        st.info(
            "AWS CUR raw exports require payer-account S3 access. FinOpsFlow implements and unit-tests "
            "`map_aws_cur_dataframe` & `normalize_aws_cur_to_focus` (keeping `BilledCost` separate from `EffectiveCost`), "
            "demonstrated below on the clearly labelled `demo_aws_cur_fixture.csv`."
        )
        norm_audit_path = REPORTS_DIR / "normalization_audit.json"
        if norm_audit_path.exists():
            na = json.loads(norm_audit_path.read_text(encoding="utf-8"))
            aws_demo = na.get("raw_format_normalization_demonstrations", {}).get("aws_cur_demo_fixture", {})
            if aws_demo.get("status") == "demonstration_normalized":
                a1, a2, a3, a4 = st.columns(4)
                a1.metric("Fixture Rows", aws_demo["row_count"])
                a2.metric("Structural Valid", "PASS" if aws_demo["is_structurally_valid"] else "FAIL")
                a3.metric("Pre/Post Billed Diff", f"${aws_demo['cost_reconciliation']['billed_cost_diff']:.4f}")
                a4.metric("Unsupported Raw Fields", len(aws_demo.get("unsupported_source_columns", [])))
                st.write("**Unsupported Raw Source Columns Logged:**", aws_demo.get("unsupported_source_columns", []))
        st.dataframe(pd.DataFrame(focus_payload["reference_rules"]["aws_cur_reference_mapping"]), use_container_width=True, hide_index=True)
