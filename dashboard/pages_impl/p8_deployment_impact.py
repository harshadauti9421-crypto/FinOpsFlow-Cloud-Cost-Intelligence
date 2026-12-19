"""Page 5: Deployment Impact Analysis (Observed Association + 40% Demo Scenario)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from analytics.deployment_impact import (
    analyze_deployment_impact,
    build_40pct_cost_per_customer_demo_scenario,
    list_deployment_events,
)
from utils.currency import convert_usd_amount, format_currency


def render(dataset: str, currency: str, plotly_template: str) -> None:
    st.header("Deployment Impact Analysis")
    st.caption(
        "Compare cloud expenditure, active users, API volume, and unit economics before vs after "
        "a release. Temporal order indicates correlation requiring investigation, never automatic causation."
    )

    tab_observed, tab_demo40 = st.tabs(
        [
            "Deployment Event Comparison (Observed + Demo Telemetry)",
            "Demonstration Scenario (+40% Cost per Customer)",
        ]
    )

    with tab_observed:
        events = list_deployment_events(dataset)
        if not events:
            st.info("No deployment events recorded for this dataset scope.")
        else:
            event_labels = {
                f"{ev['deployment_date']} — {ev['deployment_id']} ({ev['service_name']} {ev['release_version']})": ev["deployment_date"]
                for ev in events
            }
            selected_label = st.selectbox("Select Demonstration Deployment Event", list(event_labels.keys()))
            win_days = st.slider("Comparison Window (± Days Before / After Deployment)", min_value=3, max_value=10, value=5)

            impact = analyze_deployment_impact(
                dataset=dataset,
                deployment_date=event_labels[selected_label],
                window_days=win_days,
            )
            if impact["status"] != "completed":
                st.warning(impact.get("message", "Insufficient window for comparison."))
            else:
                st.warning(impact["causal_caveat"])
                st.write(f"**{impact['observed_association_summary']}**")

                bef = impact["before"]
                aft = impact["after"]
                chg = impact["percentage_changes"]

                d1, d2, d3, d4, d5 = st.columns(5)
                d1.metric(
                    "Avg Daily Cost (After)",
                    format_currency(aft["avg_daily_billed_cost"], currency, 2),
                    delta=f"{chg['avg_daily_billed_cost_pct']:+.2f}%" if chg["avg_daily_billed_cost_pct"] is not None else None,
                )
                d2.metric(
                    "Avg Active Users*",
                    f"{aft['avg_daily_active_users']:,.0f}" if aft["avg_daily_active_users"] else "N/A",
                    delta=f"{chg['avg_daily_active_users_pct']:+.2f}%" if chg["avg_daily_active_users_pct"] is not None else None,
                )
                d3.metric(
                    "Avg API Calls*",
                    f"{aft['avg_daily_api_calls']:,.0f}" if aft["avg_daily_api_calls"] else "N/A",
                    delta=f"{chg['avg_daily_api_calls_pct']:+.2f}%" if chg["avg_daily_api_calls_pct"] is not None else None,
                )
                d4.metric(
                    "Cost / Active User*",
                    format_currency(aft["avg_cost_per_active_user"], currency, 4),
                    delta=f"{chg['avg_cost_per_active_user_pct']:+.2f}%" if chg["avg_cost_per_active_user_pct"] is not None else None,
                )
                d5.metric(
                    "Cost / Premium User*",
                    format_currency(aft["avg_cost_per_premium_user"], currency, 4),
                    delta=f"{chg['avg_cost_per_premium_user_pct']:+.2f}%" if chg["avg_cost_per_premium_user_pct"] is not None else None,
                )

                comp_df = pd.DataFrame(impact["daily_series"])
                if not comp_df.empty:
                    comp_df["phase"] = comp_df["charge_date"].apply(
                        lambda d: "After Deployment" if d >= impact["deployment_date"] else "Before Deployment"
                    )
                    comp_df["cost_display"] = comp_df["total_billed_cost"].apply(lambda v: convert_usd_amount(v, currency))
                    fig_dep = px.bar(
                        comp_df,
                        x="charge_date",
                        y="cost_display",
                        color="phase",
                        title=f"Daily Cost Before vs After {impact['deployment_date']} ({currency})",
                        template=plotly_template,
                        color_discrete_map={"Before Deployment": "#6D28D9", "After Deployment": "#A78BFA"},
                    )
                    fig_dep.update_layout(height=330, yaxis_title=currency)
                    st.plotly_chart(fig_dep, use_container_width=True)

                c_svc, c_res = st.columns(2)
                with c_svc:
                    st.subheader("Top Service Spend Shifts")
                    svc_df = pd.DataFrame(impact.get("service_changes", []))
                    if not svc_df.empty:
                        st.dataframe(svc_df, use_container_width=True, hide_index=True)
                with c_res:
                    st.subheader("Top Resource Spend Shifts")
                    res_df = pd.DataFrame(impact.get("resource_changes", []))
                    if not res_df.empty:
                        st.dataframe(res_df, use_container_width=True, hide_index=True)

                st.subheader("Investigation Recommendations")
                for rec in impact.get("investigation_recommendations", []):
                    st.write(f"- {rec}")

    with tab_demo40:
        demo40 = build_40pct_cost_per_customer_demo_scenario(dataset)
        st.error(demo40["scenario_disclosure"])

        b40 = demo40["before"]
        a40 = demo40["after"]
        c40 = demo40["percentage_changes"]

        k1, k2, k3, k4 = st.columns(4)
        k1.metric(
            "Avg Daily Cost (Simulated Post)",
            format_currency(a40["avg_daily_billed_cost"], currency, 2),
            delta=f"{c40['avg_daily_billed_cost_pct']:+.1f}%",
        )
        k2.metric(
            "Active Users (Flat Baseline)",
            f"{a40['avg_daily_active_users']:,.0f}",
            delta=f"{c40['avg_daily_active_users_pct']:+.1f}%",
        )
        k3.metric(
            "Cost / Active User (Demo)",
            format_currency(a40["avg_cost_per_active_user"], currency, 4),
            delta=f"{c40['avg_cost_per_active_user_pct']:+.1f}%",
        )
        k4.metric(
            "Cost / Premium User (Demo)",
            format_currency(a40["avg_cost_per_premium_user"], currency, 4),
            delta=f"{c40['avg_cost_per_premium_user_pct']:+.1f}%",
        )

        comp_table = pd.DataFrame(
            [
                {
                    "Metric": "Avg Daily Cloud Cost",
                    "Before Deployment": format_currency(b40["avg_daily_billed_cost"], currency, 4),
                    "After Deployment (Demo +40%)": format_currency(a40["avg_daily_billed_cost"], currency, 4),
                    "% Change": f"{c40['avg_daily_billed_cost_pct']:+.1f}%",
                },
                {
                    "Metric": "Avg Daily Active Users",
                    "Before Deployment": f"{b40['avg_daily_active_users']:,.0f}",
                    "After Deployment (Demo +40%)": f"{a40['avg_daily_active_users']:,.0f}",
                    "% Change": f"{c40['avg_daily_active_users_pct']:+.1f}%",
                },
                {
                    "Metric": "Cost per Active User",
                    "Before Deployment": format_currency(b40["avg_cost_per_active_user"], currency, 6),
                    "After Deployment (Demo +40%)": format_currency(a40["avg_cost_per_active_user"], currency, 6),
                    "% Change": f"{c40['avg_cost_per_active_user_pct']:+.1f}%",
                },
                {
                    "Metric": "Cost per Premium User",
                    "Before Deployment": format_currency(b40["avg_cost_per_premium_user"], currency, 6),
                    "After Deployment (Demo +40%)": format_currency(a40["avg_cost_per_premium_user"], currency, 6),
                    "% Change": f"{c40['avg_cost_per_premium_user_pct']:+.1f}%",
                },
            ]
        )
        st.dataframe(comp_table, use_container_width=True, hide_index=True)

        if demo40.get("service_changes"):
            st.subheader("Simulated Service Cost Drivers (Demo)")
            st.dataframe(pd.DataFrame(demo40["service_changes"]), use_container_width=True, hide_index=True)

        st.subheader("Triage & Investigation Recommendations")
        for rec in demo40.get("investigation_recommendations", []):
            st.write(f"- {rec}")
