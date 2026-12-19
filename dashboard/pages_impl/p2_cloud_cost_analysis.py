"""Page 2: Cloud Cost Analysis."""

from __future__ import annotations

from typing import Any, Dict

import pandas as pd
import plotly.express as px
import streamlit as st

from analytics.duckdb.queries import get_overview_metrics, query_by_provider
from utils.currency import convert_usd_amount, format_currency


def render(
    dataset: str,
    spend_data: Dict[str, Any],
    currency: str,
    plotly_template: str,
) -> None:
    st.header("Cloud Cost Analysis")
    st.caption(
        "Multi-dimensional expenditure explorer with currency-aware display conversion "
        f"(Active scope: `{spend_data['dataset_scope']}`, Currency: `{currency}`)."
    )

    ov = spend_data["overview"]
    if int(ov.get("total_line_items") or 0) == 0:
        st.warning("No records match the current filters.")
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Filtered Billed Cost", format_currency(ov["total_billed_cost"], currency))
    c2.metric("Filtered Effective Cost", format_currency(ov["total_effective_cost"], currency))
    c3.metric("Filtered List Cost", format_currency(ov["total_list_cost"], currency))
    c4.metric("Line Items / Resources", f"{ov['total_line_items']:,} / {ov['distinct_resources']:,}")

    # AWS vs Azure comparison section (comparing AWS in FOCUS sample vs Azure EA Demo, transparently separated)
    with st.expander("AWS vs Azure Provider Comparison (Scope-Transparent)", expanded=True):
        focus_provs = {r["provider_name"]: r for r in query_by_provider("focus_sample_100k")["rows"]}
        azure_ov = get_overview_metrics("azure_ea_demo")
        comp_rows = [
            {
                "Provider / Scope": "AWS (FOCUS 1.0 Sample)",
                "Organization Scope": "focus_sandbox_multi_cloud_anonymized",
                "Line Items": focus_provs.get("AWS", {}).get("line_items", 0),
                "Billed Cost": convert_usd_amount(focus_provs.get("AWS", {}).get("billed_cost", 0.0), currency),
                "Effective Cost": convert_usd_amount(focus_provs.get("AWS", {}).get("effective_cost", 0.0), currency),
            },
            {
                "Provider / Scope": "Microsoft Azure (FOCUS Sample Subset)",
                "Organization Scope": "focus_sandbox_multi_cloud_anonymized",
                "Line Items": focus_provs.get("Microsoft", {}).get("line_items", 0),
                "Billed Cost": convert_usd_amount(focus_provs.get("Microsoft", {}).get("billed_cost", 0.0), currency),
                "Effective Cost": convert_usd_amount(focus_provs.get("Microsoft", {}).get("effective_cost", 0.0), currency),
            },
            {
                "Provider / Scope": "Microsoft Azure (EA Demo Account)",
                "Organization Scope": "microsoft_ea_demo_account",
                "Line Items": azure_ov["total_line_items"],
                "Billed Cost": convert_usd_amount(azure_ov["total_billed_cost"], currency),
                "Effective Cost": convert_usd_amount(azure_ov["total_effective_cost"], currency),
            },
        ]
        comp_df = pd.DataFrame(comp_rows)
        st.dataframe(comp_df, use_container_width=True, hide_index=True)

    tab_trend, tab_weekly, tab_svc, tab_res, tab_reg, tab_cat = st.tabs(
        [
            "Daily & Monthly Trends",
            "Weekly Expenditure",
            "Service-Wise Expenditure",
            "Resource-Wise Expenditure",
            "Region-Wise Expenditure",
            "Charge Category, Credits & Effective Cost",
        ]
    )

    with tab_trend:
        c_l, c_r = st.columns(2)
        with c_l:
            ddf = pd.DataFrame(spend_data["daily"])
            if not ddf.empty:
                ddf["billed_display"] = ddf["billed_cost"].apply(lambda v: convert_usd_amount(v, currency))
                ddf["effective_display"] = ddf["effective_cost"].apply(lambda v: convert_usd_amount(v, currency))
                fig = px.line(
                    ddf,
                    x="charge_date",
                    y=["billed_display", "effective_display"],
                    markers=True,
                    title=f"Daily Billed vs Effective Cost ({currency})",
                    template=plotly_template,
                    color_discrete_sequence=["#8B5CF6", "#C4B5FD"],
                )
                fig.update_layout(height=340, yaxis_title=currency)
                st.plotly_chart(fig, use_container_width=True)
        with c_r:
            mdf = pd.DataFrame(spend_data["monthly"])
            if not mdf.empty:
                mdf["billed_display"] = mdf["billed_cost"].apply(lambda v: convert_usd_amount(v, currency))
                fig_m = px.bar(
                    mdf,
                    x="billing_month",
                    y="billed_display",
                    color="provider_name",
                    title=f"Monthly Cost by Provider ({currency})",
                    template=plotly_template,
                    color_discrete_sequence=["#7C3AED", "#8B5CF6", "#A78BFA", "#C4B5FD"],
                )
                fig_m.update_layout(height=340)
                st.plotly_chart(fig_m, use_container_width=True)

    with tab_weekly:
        wdf = pd.DataFrame(spend_data.get("weekly", []))
        if not wdf.empty:
            wdf["billed_display"] = wdf["billed_cost"].apply(lambda v: round(convert_usd_amount(v, currency) or 0, 4))
            wdf["effective_display"] = wdf["effective_cost"].apply(lambda v: round(convert_usd_amount(v, currency) or 0, 4))
            fig_w = px.bar(
                wdf,
                x="billing_week",
                y="billed_display",
                color="provider_name",
                barmode="stack",
                title=f"Weekly Cloud Expenditure by Provider ({currency})",
                template=plotly_template,
                color_discrete_sequence=["#7C3AED", "#8B5CF6", "#A78BFA", "#C4B5FD"],
            )
            fig_w.update_layout(height=360, yaxis_title=currency)
            st.plotly_chart(fig_w, use_container_width=True)
            st.dataframe(wdf, use_container_width=True, hide_index=True)
        else:
            st.info("No weekly expenditure records match the current filters.")

    with tab_svc:
        sdf = pd.DataFrame(spend_data["by_service"])
        if not sdf.empty:
            sdf["billed_display"] = sdf["billed_cost"].apply(lambda v: round(convert_usd_amount(v, currency) or 0, 4))
            sdf["effective_display"] = sdf["effective_cost"].apply(lambda v: round(convert_usd_amount(v, currency) or 0, 4))
            fig = px.bar(
                sdf.head(15).sort_values("billed_display"),
                x="billed_display",
                y="service_name",
                color="provider_name",
                orientation="h",
                title=f"Top 15 Services ({currency})",
                template=plotly_template,
                color_discrete_sequence=["#8B5CF6", "#7C3AED", "#A78BFA"],
            )
            fig.update_layout(height=420)
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(sdf[["service_name", "provider_name", "service_category", "line_items", "billed_display", "effective_display"]], use_container_width=True, hide_index=True)

    with tab_res:
        rdf = pd.DataFrame(spend_data["by_resource"])
        if not rdf.empty:
            rdf["billed_display"] = rdf["billed_cost"].apply(lambda v: round(convert_usd_amount(v, currency) or 0, 4))
            rdf["effective_display"] = rdf["effective_cost"].apply(lambda v: round(convert_usd_amount(v, currency) or 0, 4))
            st.dataframe(rdf[["resource_id", "provider_name", "service_name", "line_items", "billed_display", "effective_display"]], use_container_width=True, hide_index=True)
        else:
            st.info("No attributed ResourceId records found for current filter selection.")

    with tab_reg:
        reg_df = pd.DataFrame(spend_data["by_region"])
        if not reg_df.empty:
            reg_df["billed_display"] = reg_df["billed_cost"].apply(lambda v: round(convert_usd_amount(v, currency) or 0, 4))
            fig_r = px.bar(
                reg_df.head(15),
                x="region_name",
                y="billed_display",
                color="provider_name",
                title=f"Top 15 Regions ({currency})",
                template=plotly_template,
                color_discrete_sequence=["#7C3AED", "#8B5CF6", "#A78BFA"],
            )
            fig_r.update_layout(height=380)
            st.plotly_chart(fig_r, use_container_width=True)
            st.dataframe(reg_df, use_container_width=True, hide_index=True)

    with tab_cat:
        cdf = pd.DataFrame(spend_data.get("by_charge_category", []))
        m1, m2, m3 = st.columns(3)
        m1.metric("Gross Usage Spend", format_currency(ov.get("gross_usage_billed_cost"), currency))
        m2.metric("Purchases & Tax", format_currency(ov.get("purchase_and_tax_billed_cost"), currency))
        m3.metric(
            "Credits & Adjustments (Preserved)",
            format_currency(ov.get("credits_and_adjustments_billed_cost"), currency),
        )
        if not cdf.empty:
            cdf["billed_display"] = cdf["billed_cost"].apply(lambda v: round(convert_usd_amount(v, currency) or 0, 4))
            cdf["effective_display"] = cdf["effective_cost"].apply(lambda v: round(convert_usd_amount(v, currency) or 0, 4))
            melted_c = cdf.melt(
                id_vars=["charge_category"],
                value_vars=["billed_display", "effective_display"],
                var_name="Cost Basis",
                value_name="Amount",
            )
            fig_c = px.bar(
                melted_c,
                x="charge_category",
                y="Amount",
                color="Cost Basis",
                barmode="group",
                title=f"Charge Category: BilledCost vs EffectiveCost ({currency})",
                template=plotly_template,
                color_discrete_sequence=["#8B5CF6", "#C4B5FD"],
            )
            fig_c.update_layout(height=360, yaxis_title=currency)
            st.plotly_chart(fig_c, use_container_width=True)
            st.dataframe(cdf, use_container_width=True, hide_index=True)
        else:
            st.info("No charge category breakdown available for current filters.")
