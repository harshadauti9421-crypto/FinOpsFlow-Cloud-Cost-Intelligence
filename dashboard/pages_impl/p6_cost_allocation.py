"""Page 6: Cost Allocation, Sankey Cost Flow & Waterfall Bridge."""

from __future__ import annotations

from typing import Any, Dict, Optional

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.charts import (
    build_cost_allocation_sankey,
    build_cost_waterfall_figure,
)
from unit_economics.engine import query_cost_allocation_summary
from utils.currency import convert_usd_amount, format_currency


def render(
    dataset: str,
    currency: str,
    plotly_template: str,
    spend_data: Optional[Dict[str, Any]] = None,
) -> None:
    st.header("Cost Allocation, Sankey Flow & Waterfall Bridge")
    st.caption(
        "Cloud Provider -> Service -> Business Unit -> Cost Allocation -> Unit Economics flow, "
        "Waterfall reconciliation, and ownership breakdown."
    )

    alloc = query_cost_allocation_summary(dataset=dataset)
    recon = alloc["reconciliation"]

    st.success(
        f"**100% Financial Reconciliation:** Allocated Total = {format_currency(recon['allocated_billed_cost'], currency, 4)} | "
        f"Source Billing Total = {format_currency(recon['source_billed_cost'], currency, 4)} | "
        f"Reconciled: **{recon['is_reconciled']}**"
    )

    # Sankey & Waterfall visual analytics
    st.subheader("Cost Allocation Flow (Sankey Diagram)")
    sankey_fig, sankey_meta = build_cost_allocation_sankey(
        dataset=dataset,
        currency=currency,
        plotly_template=plotly_template,
    )
    st.plotly_chart(sankey_fig, use_container_width=True)
    st.caption(
        f"Sankey traces positive gross expenditure ({format_currency(sankey_meta['gross_positive_spend_usd'], currency, 2)}) "
        f"across {sankey_meta['node_count']} nodes. Credits & adjustments "
        f"({format_currency(sankey_meta['negative_credits_usd'], currency, 2)}) are reconciled in the Waterfall below. "
        "Untagged BUs & Unit Economics tiers are explicitly labelled as demonstration allocations."
    )

    if spend_data and spend_data.get("overview"):
        ov = spend_data["overview"]
        gross_u = float(ov.get("gross_usage_billed_cost") or 0.0)
        purch_t = float(ov.get("purchase_and_tax_billed_cost") or 0.0)
        cred_a = float(ov.get("credits_and_adjustments_billed_cost") or 0.0)
        net_b = float(ov.get("total_billed_cost") or 0.0)
        st.subheader("Expenditure Waterfall Bridge (Gross Spend -> Credits -> Net Total)")
        wf_fig, wf_recon = build_cost_waterfall_figure(
            gross_usage_usd=gross_u,
            purchase_and_tax_usd=purch_t,
            credits_and_adjustments_usd=cred_a,
            net_billed_usd=net_b,
            currency=currency,
            plotly_template=plotly_template,
        )
        st.plotly_chart(wf_fig, use_container_width=True)
        st.caption(
            f"Waterfall Reconciliation Check: Gross ({format_currency(gross_u, currency, 4)}) + "
            f"Purchases/Tax ({format_currency(purch_t, currency, 4)}) + "
            f"Credits/Adjustments ({format_currency(cred_a, currency, 4)}) = "
            f"{format_currency(net_b, currency, 4)} | Reconciled: **{wf_recon['is_reconciled']}**"
        )

    st.divider()
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Business-Unit Costs")
        bu_df = pd.DataFrame(alloc["by_business_unit"])
        if not bu_df.empty:
            bu_df["billed_display"] = bu_df["billed_cost"].apply(lambda v: convert_usd_amount(v, currency))
            fig = px.bar(
                bu_df.head(12),
                x="business_unit",
                y="billed_display",
                template=plotly_template,
                color_discrete_sequence=["#7C3AED"],
                labels={"business_unit": "Business Unit", "billed_display": currency},
            )
            fig.update_layout(height=340)
            st.plotly_chart(fig, use_container_width=True)

    with c2:
        st.subheader("Environment-Wise Costs")
        env_df = pd.DataFrame(alloc["by_environment"])
        if not env_df.empty:
            env_df["billed_display"] = env_df["billed_cost"].apply(lambda v: convert_usd_amount(v, currency))
            fig_e = px.bar(
                env_df,
                x="environment",
                y="billed_display",
                template=plotly_template,
                color_discrete_sequence=["#8B5CF6"],
                labels={"environment": "Environment", "billed_display": currency},
            )
            fig_e.update_layout(height=340)
            st.plotly_chart(fig_e, use_container_width=True)

    c3, c4 = st.columns(2)
    with c3:
        st.subheader("Direct vs Usage-Attributed vs Shared Pool")
        m_df = pd.DataFrame(alloc["by_allocation_method"])
        if not m_df.empty:
            m_df["abs_cost"] = m_df["billed_cost"].abs()
            fig_m = px.pie(
                m_df,
                names="allocation_method",
                values="abs_cost",
                hole=0.5,
                template=plotly_template,
                color_discrete_sequence=["#8B5CF6", "#7C3AED", "#C4B5FD"],
            )
            fig_m.update_layout(height=320)
            st.plotly_chart(fig_m, use_container_width=True)
            st.dataframe(m_df.drop(columns=["abs_cost"]), use_container_width=True, hide_index=True)

    with c4:
        st.subheader("Resource Ownership & Team / Cost Center")
        own_df = pd.DataFrame(alloc["by_resource_ownership"])
        team_df = pd.DataFrame(alloc["by_team_cost_center"])
        if not own_df.empty:
            st.write("**Resource Ownership:**")
            st.dataframe(own_df, use_container_width=True, hide_index=True)
        if not team_df.empty:
            st.write("**Team / Cost Center Breakdown:**")
            st.dataframe(team_df.head(15), use_container_width=True, hide_index=True)
