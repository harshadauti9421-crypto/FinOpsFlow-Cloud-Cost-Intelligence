"""Page 4: Unit Economics."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from unit_economics.engine import (
    compute_telemetry_unit_economics,
    compute_unit_economics_summary,
)
from utils.currency import convert_usd_amount, format_currency


def render(
    dataset: str,
    user_type_filter: str,
    currency: str,
    plotly_template: str,
) -> None:
    st.header("Unit Economics Engine")
    st.caption("Connecting standardized cloud infrastructure cost to business activity and consumption units.")

    alloc_method = st.selectbox(
        "Cost Allocation Methodology (for Premium vs Non-Premium Infrastructure Split)",
        options=["usage_based", "direct", "equal"],
        format_func=lambda x: {
            "usage_based": "Usage-Based Allocation (Premium vs Free API Call Share)",
            "direct": "Direct Allocation (Tagged 'prod' Environment -> Premium; fallback to API Share)",
            "equal": "Equal Split Fallback (50% Premium / 50% Non-Premium)",
        }[x],
    )

    tel_ue = compute_telemetry_unit_economics(dataset=dataset, allocation_method=alloc_method)
    billing_ue = compute_unit_economics_summary(dataset=dataset)

    st.warning(
        "**Telemetry Transparency Notice:** "
        + tel_ue.get(
            "disclosure",
            "User-level activity metrics use clearly labelled demonstration telemetry (data/telemetry/).",
        )
    )

    kpis = tel_ue.get("kpis", {})
    recon = tel_ue.get("reconciliation", {})

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Cost per Premium User*", format_currency(kpis.get("cost_per_premium_user"), currency, 4))
    c2.metric("Cost per Active User*", format_currency(kpis.get("cost_per_active_user"), currency, 4))
    c3.metric("Cost per 1K API Calls*", format_currency(kpis.get("cost_per_1k_api_calls"), currency, 4))
    c4.metric("Premium Infra Cost*", format_currency(kpis.get("premium_infrastructure_cost"), currency, 2))
    c5.metric("Non-Premium Infra Cost*", format_currency(kpis.get("non_premium_infrastructure_cost"), currency, 2))

    st.success(
        f"**Allocation Pool Reconciliation:** Premium ({format_currency(kpis.get('premium_infrastructure_cost'), currency, 4)}) + "
        f"Non-Premium ({format_currency(kpis.get('non_premium_infrastructure_cost'), currency, 4)}) = "
        f"{format_currency(recon.get('allocated_premium_plus_non_premium'), currency, 4)} | "
        f"Original Pool: {format_currency(recon.get('original_matched_cost_pool'), currency, 4)} | "
        f"Reconciled: **{recon.get('is_reconciled')}**"
    )

    daily_df = pd.DataFrame(tel_ue.get("daily_series", []))
    monthly_df = pd.DataFrame(tel_ue.get("monthly_summary", []))

    if not daily_df.empty:
        col_l, col_r = st.columns(2)
        with col_l:
            st.subheader("Daily Cost per User Trend*")
            fig = go.Figure()
            if user_type_filter in {"All", "Premium"}:
                fig.add_trace(
                    go.Scatter(
                        x=daily_df["charge_date"],
                        y=daily_df["cost_per_premium_user"].apply(lambda v: convert_usd_amount(v, currency)),
                        mode="lines+markers",
                        name=f"Cost / Premium User ({currency})",
                        line=dict(color="#8B5CF6", width=2.5),
                    )
                )
            if user_type_filter in {"All", "Free"}:
                fig.add_trace(
                    go.Scatter(
                        x=daily_df["charge_date"],
                        y=daily_df["cost_per_active_user"].apply(lambda v: convert_usd_amount(v, currency)),
                        mode="lines+markers",
                        name=f"Cost / Active User ({currency})",
                        line=dict(color="#C4B5FD", width=2),
                    )
                )
            fig.update_layout(template=plotly_template, height=340, yaxis_title=currency)
            st.plotly_chart(fig, use_container_width=True)

        with col_r:
            st.subheader("Premium vs Non-Premium Allocated Cost*")
            melted = daily_df.melt(
                id_vars=["charge_date"],
                value_vars=["allocated_premium_cost", "allocated_non_premium_cost"],
                var_name="Tier",
                value_name="CostUSD",
            )
            if user_type_filter == "Premium":
                melted = melted[melted["Tier"] == "allocated_premium_cost"]
            elif user_type_filter == "Free":
                melted = melted[melted["Tier"] == "allocated_non_premium_cost"]
            melted["CostDisplay"] = melted["CostUSD"].apply(lambda v: convert_usd_amount(v, currency))
            fig_b = px.bar(
                melted,
                x="charge_date",
                y="CostDisplay",
                color="Tier",
                barmode="stack",
                template=plotly_template,
                color_discrete_sequence=["#8B5CF6", "#6D28D9"],
            )
            fig_b.update_layout(height=340, yaxis_title=currency)
            st.plotly_chart(fig_b, use_container_width=True)

    if not monthly_df.empty:
        st.subheader("Monthly Unit Economics Summary*")
        st.dataframe(monthly_df, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("Billing-Only Technical Unit Economics (No Telemetry Required)")
    tech_metrics = [m for m in billing_ue["metrics"] if m["status"] != "unavailable"]
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Metric": m["label"],
                    "Status": m["status"],
                    "Value": format_currency(m["value"], currency, 6) if m["unit"].startswith("USD") else f"{m['value']}%",
                    "Unit": m["unit"],
                    "Formula": m["formula"],
                }
                for m in tech_metrics
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )
