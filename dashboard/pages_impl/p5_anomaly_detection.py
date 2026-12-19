"""Page 4: Anomaly Detection & Optional Webhook Alerts."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from backend.services.finops_service import get_anomalies_payload
from models.anomaly_detection.detector import (
    detect_provider_level_anomalies,
    detect_resource_level_anomalies,
    detect_service_level_anomalies,
)
from reporting.alerts import (
    dispatch_anomaly_alerts,
    get_configured_webhook_url,
    read_alert_history,
)
from utils.currency import convert_usd_amount, format_currency


def render(dataset: str, currency: str, plotly_template: str) -> None:
    st.header("Cloud Cost Anomaly Detection")
    st.caption(
        "Isolation Forest + statistical baselines (7-day rolling mean, IQR, Z-score). "
        "Note: Anomalies indicate statistical deviations requiring investigation, not proof of waste or fraud."
    )

    anom = get_anomalies_payload(dataset)
    records = anom.get("records", [])
    unusual = [r for r in records if r.get("is_anomaly")]
    svc_anoms = detect_service_level_anomalies(dataset)
    res_anoms = detect_resource_level_anomalies(dataset)
    prov_anoms = detect_provider_level_anomalies(dataset)
    high_priority = [r for r in unusual if abs(r.get("z_score", 0)) >= 1.5 or r.get("iqr_outlier")] + [
        s for s in svc_anoms if s["priority"] == "High"
    ]

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Daily Anomalies", anom.get("anomaly_count", 0))
    c2.metric("High-Priority Signals", len(high_priority))
    c3.metric("Service Spikes", len(svc_anoms))
    c4.metric("Resource Spikes", len(res_anoms))
    c5.metric(
        "Historical Daily Mean",
        format_currency(anom.get("statistical_baselines", {}).get("historical_mean"), currency),
    )

    if records:
        rdf = pd.DataFrame(records)
        rdf["actual_display"] = rdf["actual_expenditure"].apply(lambda v: convert_usd_amount(v, currency))
        rdf["rolling_display"] = rdf["rolling_7d_average"].apply(lambda v: convert_usd_amount(v, currency))
        udf = rdf[rdf["is_anomaly"]]

        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=rdf["charge_date"],
                y=rdf["actual_display"],
                mode="lines+markers",
                name=f"Observed Daily Cost ({currency})",
                line=dict(color="#8B5CF6", width=2.5),
            )
        )
        fig.add_trace(
            go.Scatter(
                x=rdf["charge_date"],
                y=rdf["rolling_display"],
                mode="lines",
                name="7-Day Rolling Average",
                line=dict(color="#C4B5FD", width=2, dash="dash"),
            )
        )
        if not udf.empty:
            fig.add_trace(
                go.Scatter(
                    x=udf["charge_date"],
                    y=udf["actual_display"],
                    mode="markers",
                    name="Unusual Spending (Isolation Forest)",
                    marker=dict(color="#F59E0B", size=12, symbol="diamond"),
                )
            )
        fig.update_layout(
            title=f"Daily Cost Deviations & Flagged Anomalies ({currency})",
            template=plotly_template,
            height=360,
            yaxis_title=currency,
        )
        st.plotly_chart(fig, use_container_width=True)

    tab_daily, tab_svc, tab_res, tab_prov, tab_alerts = st.tabs(
        [
            "Daily Anomalies",
            "Service-Level Spikes",
            "Resource-Level Spikes",
            "Provider-Level Shifts",
            "Webhook Alerts",
        ]
    )

    with tab_daily:
        if unusual:
            display_rows = [
                {
                    "Date": r["charge_date"],
                    "Provider": r["affected_provider"],
                    "Service": r["affected_service"],
                    "Resource": r.get("affected_resource") or "Account-level",
                    "Actual Cost": format_currency(r["actual_expenditure"], currency, 2),
                    "Expected Baseline": format_currency(r.get("expected_baseline", r["historical_average"]), currency, 2),
                    "% Change": f"{r['pct_cost_change']:+.1f}%" if r.get("pct_cost_change") is not None else "N/A",
                    "Score": r.get("anomaly_score", r.get("anomaly_severity")),
                    "Method": r.get("detection_method", "IsolationForest"),
                    "Explanation": r["explanation"],
                    "Investigation": " | ".join(r.get("suggested_investigation", [])),
                }
                for r in unusual
            ]
            st.dataframe(pd.DataFrame(display_rows), use_container_width=True, hide_index=True)
        else:
            st.info("No daily anomalies detected in this contiguous observation window.")

    with tab_svc:
        if svc_anoms:
            s_rows = [
                {
                    "Date": s["charge_date"],
                    "Provider": s["provider_name"],
                    "Service": s["service_name"],
                    "Actual Cost": format_currency(s["observed_cost"], currency, 2),
                    "Expected Baseline": format_currency(s["baseline_mean_cost"], currency, 2),
                    "% Change": f"{s['pct_change_vs_baseline']:+.1f}%",
                    "Z-Score": s["z_score"],
                    "Priority": s["priority"],
                    "Suggestion": s["suggestion"],
                }
                for s in svc_anoms[:40]
            ]
            st.dataframe(pd.DataFrame(s_rows), use_container_width=True, hide_index=True)
        else:
            st.info("No service-level Z-score anomalies detected.")

    with tab_res:
        if res_anoms:
            r_rows = [
                {
                    "Date": r["charge_date"],
                    "Provider": r["provider_name"],
                    "Service": r["service_name"],
                    "Resource": r["resource_id"],
                    "Actual Cost": format_currency(r["observed_cost"], currency, 4),
                    "Expected Baseline": format_currency(r["expected_baseline"], currency, 4),
                    "% Change": f"{r['pct_change_vs_baseline']:+.1f}%",
                    "Score": r["anomaly_score"],
                    "Method": r["detection_method"],
                    "Priority": r["priority"],
                    "Suggestion": r["suggestion"],
                }
                for r in res_anoms[:40]
            ]
            st.dataframe(pd.DataFrame(r_rows), use_container_width=True, hide_index=True)
        else:
            st.info("No resource-level Z-score anomalies detected.")

    with tab_prov:
        if prov_anoms:
            p_rows = [
                {
                    "Date": p["charge_date"],
                    "Provider": p["provider_name"],
                    "Actual Cost": format_currency(p["observed_cost"], currency, 2),
                    "Expected Baseline": format_currency(p["expected_baseline"], currency, 2),
                    "% Change": f"{p['pct_change_vs_baseline']:+.1f}%",
                    "Score": p["anomaly_score"],
                    "Method": p["detection_method"],
                    "Suggestion": p["suggestion"],
                }
                for p in prov_anoms[:25]
            ]
            st.dataframe(pd.DataFrame(p_rows), use_container_width=True, hide_index=True)
        else:
            st.info("No provider-level daily anomalies detected.")

    with tab_alerts:
        configured = bool(get_configured_webhook_url())
        st.write(
            f"**Webhook Environment Configuration (`FINOPSFLOW_WEBHOOK_URL`):** "
            f"{'Configured' if configured else 'Not Configured (Optional — application runs normally without webhook)'}"
        )
        col_btn1, col_btn2 = st.columns(2)
        if col_btn1.button("Run Alert Dry-Run (Test Mode)", key="btn_alert_test"):
            res = dispatch_anomaly_alerts(
                dataset_scope=anom["dataset_scope"],
                anomaly_records=unusual,
                test_mode=True,
            )
            st.success(f"Dry-run completed: {res['dry_run_count']} alert payloads validated.")
            if res["results"]:
                st.json(res["results"][0]["payload"])
        if col_btn2.button("Dispatch Live Webhook Alerts", key="btn_alert_live", disabled=not configured):
            res = dispatch_anomaly_alerts(
                dataset_scope=anom["dataset_scope"],
                anomaly_records=unusual,
                test_mode=False,
            )
            st.info(
                f"Sent: {res['sent_count']} | Skipped Duplicates: {res['skipped_duplicate_count']} | "
                f"Failed: {res['failed_count']}"
            )
        history = read_alert_history(limit=20)
        if history:
            st.write("**Recent Notification Status Log (`logs/alert_notifications.jsonl`):**")
            st.dataframe(pd.DataFrame(history), use_container_width=True, hide_index=True)
