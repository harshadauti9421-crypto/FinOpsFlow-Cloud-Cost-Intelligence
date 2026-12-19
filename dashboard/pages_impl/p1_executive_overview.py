"""Page 1: Executive Overview."""

from __future__ import annotations

import json
from typing import Any, Dict

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from analytics.deployment_impact import list_deployment_events
from backend.services.finops_service import (
    get_anomalies_payload,
    get_forecast_payload,
    get_recommendations_payload,
)
from data_engineering.ingestion.base_ingestor import DEFAULT_LEDGER_PATH
from unit_economics.engine import compute_telemetry_unit_economics
from utils.currency import convert_usd_amount, format_currency


def render(
    dataset: str,
    spend_data: Dict[str, Any],
    currency: str,
    plotly_template: str,
) -> None:
    st.markdown(
        """
        <div style="display:flex;align-items:center;gap:12px;margin-bottom:6px;">
            <div style="width:34px;height:34px;border-radius:9px;background:rgba(124,58,237,0.18);border:1px solid #30204A;display:flex;align-items:center;justify-content:center;color:#A78BFA;font-weight:700;font-size:1rem;">&#9672;</div>
            <div>
                <h2 style="margin:0;padding:0;font-size:1.55rem;color:#F8FAFC;">Executive Overview</h2>
                <div style="color:#B8B1CC;font-size:0.88rem;">Your cloud financial insights at a glance.</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption(f"Isolated organization scope: `{spend_data['dataset_scope']}` | Display currency: `{currency}`")

    ov = spend_data["overview"]
    providers = spend_data["by_provider"]
    monthly = spend_data["monthly"]
    services = spend_data["by_service"]
    daily = spend_data["daily"]

    if int(ov.get("total_line_items") or 0) == 0:
        st.warning("No billing records match the active filters. Adjust filters in the sidebar.")
        return

    prov_map = {p["provider_name"]: float(p["billed_cost"]) for p in providers}
    aws_cost = prov_map.get("AWS")
    azure_cost = prov_map.get("Microsoft")

    tel_ue = compute_telemetry_unit_economics(dataset=dataset, allocation_method="usage_based")
    ue_kpis = tel_ue.get("kpis", {})

    # Single horizontal row of 4 KPI cards matching the Black & Purple layout
    k1, k2, k3, k4 = st.columns(4)
    total_billed = ov.get("total_billed_cost")
    k1.metric(
        "Total Cloud Spend",
        format_currency(total_billed, currency) if total_billed is not None else "Unavailable",
        help=f"Reconciled DuckDB BilledCost across {ov.get('total_line_items', 0):,} line items.",
    )
    k2.metric(
        "Cost per Premium User*",
        format_currency(ue_kpis.get("cost_per_premium_user"), currency, decimals=4)
        if ue_kpis.get("cost_per_premium_user") is not None
        else "Unavailable",
        help="Computed using clearly labelled demonstration telemetry (usage-based API share).",
    )
    k3.metric(
        "Cost per Active User*",
        format_currency(ue_kpis.get("cost_per_active_user"), currency, decimals=4)
        if ue_kpis.get("cost_per_active_user") is not None
        else "Unavailable",
        help="Computed using clearly labelled demonstration telemetry.",
    )
    k4.metric(
        "Cost per API Call*",
        format_currency(ue_kpis.get("cost_per_api_call"), currency, decimals=6)
        if ue_kpis.get("cost_per_api_call") is not None
        else "Unavailable",
        help="Computed using clearly labelled demonstration telemetry (Total Cost / Total API Calls).",
    )

    st.markdown(
        """
        <div class="finops-banner">
            <strong>Data Authenticity Notice:</strong> *User &amp; API unit economics combine genuine DuckDB billing totals
            with clearly labelled demonstration telemetry (<code>data/telemetry/</code>). All cloud spend totals reflect the active dataset scope.
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Middle row: Cloud Spend Breakdown (donut with centered total) + Spend Trend (daily + optional actual projection)
    col_left, col_right = st.columns([1, 1.35])

    with col_left:
        st.subheader("Cloud Spend Breakdown")
        if providers:
            pdf = pd.DataFrame(providers)
            pdf["display_cost"] = pdf["billed_cost"].apply(lambda v: abs(float(convert_usd_amount(v, currency) or 0.0)))
            total_disp = format_currency(total_billed, currency, decimals=2) if total_billed is not None else "N/A"
            fig_p = px.pie(
                pdf,
                names="provider_name",
                values="display_cost",
                hole=0.64,
                template=plotly_template,
                color_discrete_sequence=["#7C3AED", "#8B5CF6", "#A78BFA", "#C4B5FD", "#D946EF"],
            )
            fig_p.update_traces(
                textposition="inside",
                textinfo="percent",
                hovertemplate="<b>%{label}</b><br>Share: %{percent}<br>Spend: %{value:,.2f} " + currency + "<extra></extra>",
                marker=dict(line=dict(color="#080710", width=2)),
            )
            fig_p.update_layout(
                height=340,
                margin=dict(t=24, b=20, l=10, r=10),
                legend=dict(orientation="h", yanchor="bottom", y=-0.16, xanchor="center", x=0.5),
                annotations=[
                    dict(
                        text=f"<span style='font-size:11px;color:#B8B1CC'>Total Spend</span><br><b>{total_disp}</b>",
                        x=0.5,
                        y=0.5,
                        font=dict(size=15, color="#F8FAFC"),
                        showarrow=False,
                    )
                ],
            )
            st.plotly_chart(fig_p, use_container_width=True)
            p_c1, p_c2 = st.columns(2)
            p_c1.metric("AWS Spend", format_currency(aws_cost, currency) if aws_cost is not None else "N/A in Scope")
            p_c2.metric("Azure Spend", format_currency(azure_cost, currency) if azure_cost is not None else "N/A in Scope")
        else:
            st.info("No provider spend breakdown available for active filters.")

    with col_right:
        st.subheader("Spend Trend")
        if daily:
            ddf = pd.DataFrame(daily)
            ddf["billed_display"] = ddf["billed_cost"].apply(lambda v: convert_usd_amount(v, currency))
            ddf["effective_display"] = ddf["effective_cost"].apply(lambda v: convert_usd_amount(v, currency))
            fig_d = go.Figure()
            fig_d.add_trace(
                go.Scatter(
                    x=ddf["charge_date"],
                    y=ddf["billed_display"],
                    mode="lines+markers",
                    name=f"BilledCost ({currency})",
                    line=dict(color="#8B5CF6", width=2.8),
                    marker=dict(color="#C4B5FD", size=5),
                    fill="tozeroy",
                    fillcolor="rgba(124, 58, 237, 0.16)",
                )
            )
            fig_d.add_trace(
                go.Scatter(
                    x=ddf["charge_date"],
                    y=ddf["effective_display"],
                    mode="lines",
                    name=f"EffectiveCost ({currency})",
                    line=dict(color="#C4B5FD", width=2, dash="dot"),
                )
            )
            # Only add forecast trace when real OLS forecast is completed for full scope
            try:
                fcst = get_forecast_payload(dataset)
                net_fcst = fcst.get("primary_net_billed", {})
                if net_fcst.get("status") == "completed" and net_fcst.get("forward_7d_projection"):
                    fdf = pd.DataFrame(net_fcst["forward_7d_projection"])
                    fdf["pred_display"] = fdf["predicted_cost"].apply(lambda v: convert_usd_amount(v, currency))
                    fig_d.add_trace(
                        go.Scatter(
                            x=fdf["charge_date"],
                            y=fdf["pred_display"],
                            mode="lines+markers",
                            name=f"7d OLS Projection ({currency})",
                            line=dict(color="#D946EF", width=2, dash="dash"),
                            marker=dict(color="#D946EF", size=5),
                        )
                    )
            except Exception:
                pass

            fig_d.update_layout(
                template=plotly_template,
                height=340,
                margin=dict(t=24, b=20, l=10, r=10),
                yaxis_title=currency,
                legend=dict(orientation="h", yanchor="bottom", y=-0.22, xanchor="center", x=0.5),
            )
            st.plotly_chart(fig_d, use_container_width=True)
        elif monthly:
            mdf = pd.DataFrame(monthly)
            mdf["billed_display"] = mdf["billed_cost"].apply(lambda v: convert_usd_amount(v, currency))
            fig_m = px.bar(
                mdf,
                x="billing_month",
                y="billed_display",
                color="provider_name",
                barmode="stack",
                template=plotly_template,
                color_discrete_sequence=["#7C3AED", "#8B5CF6", "#A78BFA", "#C4B5FD"],
            )
            fig_m.update_layout(height=340, margin=dict(t=24, b=20, l=10, r=10))
            st.plotly_chart(fig_m, use_container_width=True)
        else:
            st.info("No trend rows available for current filters.")

    # Bottom 3 horizontal cards: Top Services by Cost | Key Insights | Recent Activity
    try:
        anom = get_anomalies_payload(dataset)
        flagged = [r for r in anom.get("records", []) if r.get("is_anomaly")]
    except Exception:
        anom = {"records": [], "anomaly_count": 0}
        flagged = []

    b1, b2, b3 = st.columns(3)

    with b1:
        st.subheader("Top Services by Cost")
        if services:
            sdf = pd.DataFrame(services[:8]).sort_values("billed_cost", ascending=True)
            sdf["billed_display"] = sdf["billed_cost"].apply(lambda v: convert_usd_amount(v, currency))
            fig_s = go.Figure(
                go.Bar(
                    x=sdf["billed_display"],
                    y=sdf["service_name"],
                    orientation="h",
                    marker=dict(
                        color=sdf["billed_display"],
                        colorscale=[[0.0, "#6D28D9"], [0.55, "#8B5CF6"], [1.0, "#C4B5FD"]],
                    ),
                    text=sdf["billed_display"].apply(lambda v: f"{v:,.2f}"),
                    textposition="outside",
                    hovertemplate="<b>%{y}</b><br>Cost: %{x:,.2f} " + currency + "<extra></extra>",
                )
            )
            fig_s.update_layout(
                template=plotly_template,
                height=340,
                margin=dict(t=18, b=18, l=10, r=36),
                xaxis_title=currency,
                yaxis_title="",
                showlegend=False,
            )
            st.plotly_chart(fig_s, use_container_width=True)
        else:
            st.info("No service cost rows match current filters.")

    with b2:
        st.subheader("Key Insights")
        insights_html = []
        eff_total = float(ov.get("total_effective_cost") or 0.0)
        bill_total = float(total_billed or 0.0)
        if bill_total > 0 and eff_total <= bill_total:
            savings_pct = ((bill_total - eff_total) / bill_total) * 100.0
            insights_html.append(
                f'<div class="finops-insight-item" style="border-left:3px solid #22C55E;">'
                f'<strong style="color:#22C55E;">&#9679; Effective Rate Variance:</strong> '
                f'EffectiveCost is {savings_pct:.2f}% below BilledCost ({format_currency(bill_total - eff_total, currency, 2)}).'
                f'</div>'
            )
        if services:
            top_svc = services[0]
            svc_share = (float(top_svc["billed_cost"]) / bill_total * 100.0) if bill_total > 0 else 0.0
            insights_html.append(
                f'<div class="finops-insight-item" style="border-left:3px solid #8B5CF6;">'
                f'<strong style="color:#A78BFA;">&#9679; Top Cost Driver:</strong> '
                f'{top_svc["service_name"]} ({top_svc["provider_name"]}) represents {svc_share:.1f}% of filtered spend '
                f'({format_currency(top_svc["billed_cost"], currency, 2)}).'
                f'</div>'
            )
        if flagged:
            top_anom = sorted(flagged, key=lambda x: x["charge_date"], reverse=True)[0]
            insights_html.append(
                f'<div class="finops-insight-item" style="border-left:3px solid #F59E0B;">'
                f'<strong style="color:#F59E0B;">&#9679; Spend Anomaly Signal:</strong> '
                f'{len(flagged)} anomaly day(s) flagged; latest on {top_anom["charge_date"]} '
                f'({top_anom.get("affected_service", "N/A")} — {format_currency(top_anom["actual_expenditure"], currency, 2)}).'
                f'</div>'
            )
        try:
            recs = get_recommendations_payload(dataset).get("recommendations", [])
            if recs:
                first_rec = recs[0]
                insights_html.append(
                    f'<div class="finops-insight-item" style="border-left:3px solid #8B5CF6;">'
                    f'<strong style="color:#C4B5FD;">&#9679; {first_rec.get("category", "Optimization Note")}:</strong> '
                    f'{first_rec.get("problem_identified", "")}'
                    f'</div>'
                )
        except Exception:
            pass

        if insights_html:
            st.markdown("".join(insights_html), unsafe_allow_html=True)
        else:
            st.info("No insights generated for the current filter selection.")

    with b3:
        st.subheader("Recent Activity")
        activity_html = []
        for r in sorted(flagged, key=lambda x: x["charge_date"], reverse=True)[:3]:
            activity_html.append(
                f'<div class="finops-insight-item" style="border-left:3px solid #F59E0B;">'
                f'<strong style="color:#F59E0B;">Anomaly Alert ({r["charge_date"]})</strong><br/>'
                f'{r.get("affected_provider", "")} / {r.get("affected_service", "Account")} &mdash; '
                f'{format_currency(r["actual_expenditure"], currency, 2)} ({r.get("detection_method", "IsolationForest")})'
                f'</div>'
            )
        try:
            dep_events = list_deployment_events(dataset)
            for ev in sorted(dep_events, key=lambda x: x["deployment_date"], reverse=True)[:2]:
                activity_html.append(
                    f'<div class="finops-insight-item" style="border-left:3px solid #8B5CF6;">'
                    f'<strong style="color:#A78BFA;">Demo Deployment ({ev["deployment_date"]})</strong><br/>'
                    f'{ev["deployment_id"]} &bull; {ev["service_name"]} {ev["release_version"]}'
                    f'</div>'
                )
        except Exception:
            pass
        try:
            if DEFAULT_LEDGER_PATH.exists():
                lines = [ln for ln in DEFAULT_LEDGER_PATH.read_text(encoding="utf-8").splitlines() if ln.strip()]
                if lines:
                    last_led = json.loads(lines[-1])
                    activity_html.append(
                        f'<div class="finops-insight-item" style="border-left:3px solid #22C55E;">'
                        f'<strong style="color:#22C55E;">Ingestion Ledger ({last_led.get("status", "ok")})</strong><br/>'
                        f'{last_led.get("dataset_key", "dataset")} &bull; {last_led.get("rows_ingested", 0):,} rows '
                        f'({last_led.get("timestamp_utc", "")[:19]})'
                        f'</div>'
                    )
        except Exception:
            pass

        if activity_html:
            st.markdown("".join(activity_html[:5]), unsafe_allow_html=True)
        else:
            st.info("No recent anomaly, deployment, or ingestion events recorded.")
