"""FinOpsFlow — Cloud Cost Intelligence & Unit Economics Engine (Streamlit App)."""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root is on sys.path when invoked via `streamlit run dashboard/app.py`
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from analytics.duckdb.queries import query_filter_options, query_filtered_spend_summary
from analytics.duckdb.run_phase4 import ensure_duckdb_initialized
from dashboard.pages_impl import (
    p1_executive_overview,
    p2_cloud_cost_analysis,
    p3_focus_standardization,
    p4_unit_economics,
    p5_anomaly_detection,
    p6_cost_allocation,
    p7_data_management,
    p8_deployment_impact,
)
from dashboard.theme import apply_theme
from reporting.exporter import export_report_bytes
from utils.currency import get_currency_info, list_supported_currencies


st.set_page_config(
    page_title="FinOpsFlow — Cloud Cost Intelligence & Unit Economics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource(show_spinner="Initializing DuckDB analytical warehouse from FOCUS 1.0 Parquet...")
def _bootstrap_database() -> None:
    ensure_duckdb_initialized()


def main() -> None:
    _bootstrap_database()
    st.sidebar.markdown(
        """
        <div style="display:flex;align-items:center;gap:10px;padding:4px 2px 12px 2px;">
            <div style="width:36px;height:36px;border-radius:10px;background:linear-gradient(135deg,#7C3AED 0%,#8B5CF6 100%);display:flex;align-items:center;justify-content:center;color:#FFFFFF;font-weight:800;font-size:0.95rem;box-shadow:0 4px 12px rgba(124,58,237,0.35);">FF</div>
            <div>
                <div style="color:#F8FAFC;font-weight:700;font-size:1.05rem;line-height:1.15;">FinOpsFlow</div>
                <div style="color:#C4B5FD;font-size:0.74rem;">Cloud Cost Intelligence</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    theme_mode = st.sidebar.radio("Theme", ["Light", "Dark"], horizontal=True)
    plotly_template = apply_theme(theme_mode)

    page = st.sidebar.radio(
        "Navigation",
        [
            "Executive Overview",
            "Cloud Cost Analysis",
            "Unit Economics",
            "Anomaly Detection",
            "Deployment Impact",
            "Cost Allocation",
            "FOCUS Data Quality",
            "Data Management",
        ],
    )

    st.sidebar.divider()
    st.sidebar.subheader("Global Filters")

    dataset = st.sidebar.selectbox(
        "Organization Dataset Scope",
        options=["focus_sample_100k", "azure_ea_demo"],
        format_func=lambda k: (
            "FOCUS 1.0 Multi-Cloud Sample (100K)"
            if k == "focus_sample_100k"
            else "Microsoft Azure EA Demo (135K)"
        ),
    )

    mvp_aws_azure_only = st.sidebar.checkbox(
        "MVP Scope: AWS & Azure Only",
        value=False,
        help="Exclude Oracle (683 rows) and Google Cloud (2 rows) to focus strictly on AWS + Microsoft Azure.",
    )

    try:
        opts = query_filter_options(dataset)
    except Exception as exc:
        st.error(f"Analytical database unavailable: {exc}")
        st.stop()

    min_d = opts.get("min_date") or "2024-01-01"
    max_d = opts.get("max_date") or "2024-12-31"
    date_from = st.sidebar.text_input("Date From (YYYY-MM-DD)", value=min_d)
    date_to = st.sidebar.text_input("Date To (YYYY-MM-DD)", value=max_d)

    provider = st.sidebar.selectbox("Cloud Provider", ["All"] + opts.get("providers", []))
    service = st.sidebar.selectbox("Service", ["All"] + opts.get("services", []))
    resource = st.sidebar.selectbox("Resource ID", ["All"] + opts.get("resources", []))
    region = st.sidebar.selectbox("Region", ["All"] + opts.get("regions", []))
    charge_category = st.sidebar.selectbox("Charge Category", ["All"] + opts.get("charge_categories", []))
    environment = st.sidebar.selectbox("Environment", ["All"] + opts.get("environments", []))
    user_type = st.sidebar.selectbox("User Type (Telemetry)", ["All", "Premium", "Free"])

    currency = st.sidebar.selectbox("Display Currency", list_supported_currencies(), index=0)
    fx_info = get_currency_info(currency)
    if currency != "USD":
        st.sidebar.caption(
            f"FX: 1 USD = {fx_info['rate_from_usd']} {currency} (Static reference {fx_info['rate_date']})"
        )

    with st.spinner("Querying DuckDB analytical marts..."):
        try:
            spend_data = query_filtered_spend_summary(
                dataset=dataset,
                date_from=date_from or None,
                date_to=date_to or None,
                provider=None if provider == "All" else provider,
                service_name=None if service == "All" else service,
                region_name=None if region == "All" else region,
                environment=None if environment == "All" else environment,
                resource_id=None if resource == "All" else resource,
                charge_category=None if charge_category == "All" else charge_category,
                mvp_aws_azure_only=mvp_aws_azure_only,
            )
        except Exception as exc:
            st.error(f"Query failed: {exc}")
            st.stop()

    col_hdr, col_exp = st.columns([5, 1])
    with col_hdr:
        st.markdown(
            f"""
            <div class="finops-app-header">
                <div class="finops-header-left">
                    <div class="finops-logo-badge">FF</div>
                    <div>
                        <div class="finops-header-title">FinOpsFlow</div>
                        <div class="finops-header-subtitle">Cloud Cost Intelligence &amp; Unit Economics Engine</div>
                    </div>
                </div>
                <div class="finops-header-pills">
                    <span class="finops-pill">Range: {date_from or min_d} &rarr; {date_to or max_d}</span>
                    <span class="finops-pill">Scope: {spend_data['dataset_scope']}</span>
                    <span class="finops-pill">Currency: {currency}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_exp:
        try:
            csv_bytes, csv_mime, csv_name = export_report_bytes("daily_cost", fmt="csv", dataset=dataset)
            st.download_button(
                "Export CSV",
                data=csv_bytes,
                file_name=csv_name,
                mime=csv_mime,
                key=f"hdr_export_{dataset}",
                use_container_width=True,
            )
        except Exception:
            st.caption("Export unavailable")

    if page == "Executive Overview":
        p1_executive_overview.render(dataset, spend_data, currency, plotly_template)
    elif page == "Cloud Cost Analysis":
        p2_cloud_cost_analysis.render(dataset, spend_data, currency, plotly_template)
    elif page == "Unit Economics":
        p4_unit_economics.render(dataset, user_type, currency, plotly_template)
    elif page == "Anomaly Detection":
        p5_anomaly_detection.render(dataset, currency, plotly_template)
    elif page == "Deployment Impact":
        p8_deployment_impact.render(dataset, currency, plotly_template)
    elif page == "Cost Allocation":
        p6_cost_allocation.render(dataset, currency, plotly_template, spend_data=spend_data)
    elif page == "FOCUS Data Quality":
        p3_focus_standardization.render(dataset, currency)
    elif page == "Data Management":
        p7_data_management.render(dataset)


if __name__ == "__main__":
    main()
