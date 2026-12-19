"""Rule-based FinOps Optimization Recommendations Engine.

Generates transparent, evidence-backed recommendations strictly from actual
DuckDB spend marts and Phase 6 Isolation Forest anomaly results.
- Never invents CPU/memory utilization telemetry.
- Never claims guaranteed savings without supporting rate/utilization proof.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import duckdb

from analytics.duckdb.queries import DUCKDB_PATH, resolve_scope
from models.anomaly_detection.detector import run_anomaly_detection


def generate_recommendations(
    dataset: str = "focus_sample_100k",
    anomaly_result: Optional[Dict[str, Any]] = None,
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Evaluate deterministic FinOps governance and spend-optimization rules."""
    scope = resolve_scope(dataset)
    if anomaly_result is None:
        anomaly_result = run_anomaly_detection(dataset=dataset, db_path=db_path)

    recommendations: List[Dict[str, Any]] = []
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        # 1. Unexpected positive spend spikes from Isolation Forest
        unusual_pos = [
            r
            for r in anomaly_result.get("records", [])
            if r["is_anomaly"] and r["actual_expenditure"] > r["historical_average"]
        ]
        if unusual_pos:
            top_spike = max(unusual_pos, key=lambda x: x["actual_expenditure"])
            recommendations.append(
                {
                    "id": "REC-ANOMALY-SPIKE",
                    "category": "Unusual Spending Spike",
                    "problem_identified": (
                        f"Unusual daily spend spike detected on {top_spike['charge_date']} "
                        f"(${top_spike['actual_expenditure']:.2f} vs historical mean ${top_spike['historical_average']:.2f})."
                    ),
                    "affected_resource_or_service": (
                        f"{top_spike.get('affected_provider')} / {top_spike.get('affected_service')}"
                    ),
                    "current_expenditure": round(float(top_spike["actual_expenditure"]), 4),
                    "supporting_evidence": top_spike["explanation"],
                    "recommended_action": (
                        f"Review usage logs and billing line items for {top_spike.get('affected_service')} "
                        f"on {top_spike['charge_date']} to confirm whether the increase reflects planned scaling or misconfiguration."
                    ),
                    "estimated_savings": None,
                    "calculation_methodology": "Isolation Forest + 7-day rolling mean comparison on mart_anomaly_features.",
                    "confidence_level": "Medium (statistical anomaly; requires owner verification)",
                }
            )

        # 2. Service-level daily spike relative to service mean
        svc_spikes = con.execute(
            """
            WITH svc_daily AS (
                SELECT
                    provider_name,
                    service_name,
                    charge_date::VARCHAR AS charge_date,
                    SUM(billed_cost) AS day_cost
                FROM mart_cloud_spend
                WHERE dataset_scope = ?
                GROUP BY 1, 2, 3
            ),
            svc_stats AS (
                SELECT
                    provider_name,
                    service_name,
                    AVG(day_cost) AS mean_day_cost,
                    MAX(day_cost) AS peak_day_cost,
                    SUM(day_cost) AS total_service_cost,
                    ARG_MAX(charge_date, day_cost) AS peak_date
                FROM svc_daily
                GROUP BY 1, 2
            )
            SELECT
                provider_name,
                service_name,
                peak_date,
                ROUND(mean_day_cost, 4) AS mean_day_cost,
                ROUND(peak_day_cost, 4) AS peak_day_cost,
                ROUND(total_service_cost, 4) AS total_service_cost,
                ROUND(peak_day_cost / NULLIF(mean_day_cost, 0), 2) AS spike_ratio
            FROM svc_stats
            WHERE mean_day_cost > 0.5
              AND peak_day_cost > mean_day_cost * 2.2
            ORDER BY peak_day_cost DESC
            LIMIT 3
            """,
            [scope],
        ).fetchall()

        for idx, row in enumerate(svc_spikes, start=1):
            prov, svc, peak_dt, mean_c, peak_c, tot_c, ratio = row
            recommendations.append(
                {
                    "id": f"REC-SVC-SPIKE-{idx}",
                    "category": "Service Cost Surge",
                    "problem_identified": (
                        f"{svc} ({prov}) peaked at ${peak_c:.2f} on {peak_dt}, which is {ratio}x its daily average (${mean_c:.2f})."
                    ),
                    "affected_resource_or_service": f"{prov} / {svc}",
                    "current_expenditure": float(tot_c),
                    "supporting_evidence": (
                        f"Peak daily billed cost=${peak_c:.2f} vs service mean=${mean_c:.2f} across active days."
                    ),
                    "recommended_action": (
                        f"Inspect SKU quantities and commitment coverage for {svc} around {peak_dt}."
                    ),
                    "estimated_savings": None,
                    "calculation_methodology": "peak_day_cost / mean_day_cost > 2.2x on services with mean_day_cost > $0.50.",
                    "confidence_level": "Medium (billing variance observed; runtime utilization not available)",
                }
            )

        # 3. High-cost individual resource concentration
        top_res = con.execute(
            """
            WITH tot AS (
                SELECT SUM(billed_cost) AS attr_total
                FROM mart_resource_spend
                WHERE dataset_scope = ? AND has_resource_id = TRUE
            )
            SELECT
                r.provider_name,
                r.service_name,
                r.resource_id,
                r.environment,
                ROUND(r.billed_cost, 4) AS billed_cost,
                ROUND((r.billed_cost / NULLIF(t.attr_total, 0)) * 100.0, 2) AS share_pct
            FROM mart_resource_spend r, tot t
            WHERE r.dataset_scope = ?
              AND r.has_resource_id = TRUE
              AND r.billed_cost > 0
            ORDER BY r.billed_cost DESC
            LIMIT 2
            """,
            [scope, scope],
        ).fetchall()

        for idx, row in enumerate(top_res, start=1):
            prov, svc, rid, env_tag, r_cost, share = row
            recommendations.append(
                {
                    "id": f"REC-HIGH-RES-{idx}",
                    "category": "High-Cost Resource Concentration",
                    "problem_identified": (
                        f"Single resource '{rid}' ({svc}) accounts for ${r_cost:,.2f} ({share}% of attributed resource spend)."
                    ),
                    "affected_resource_or_service": rid,
                    "current_expenditure": float(r_cost),
                    "supporting_evidence": (
                        f"Provider={prov}, Service={svc}, Environment tag={env_tag}."
                    ),
                    "recommended_action": (
                        "Verify reservation/savings-plan coverage and workload sizing with the resource owner "
                        "(runtime CPU/RAM telemetry not included in billing data)."
                    ),
                    "estimated_savings": None,
                    "calculation_methodology": "Resource billed_cost / total attributed resource spend.",
                    "confidence_level": "High (direct billing concentration; optimization potential depends on utilization)",
                }
            )

        # 4. Development environment cost review (ONLY when genuine dev tags exist!)
        dev_row = con.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN LOWER(environment) IN ('dev', 'development') THEN billed_cost ELSE 0 END), 0.0) AS dev_cost,
                COALESCE(SUM(CASE WHEN LOWER(environment) IN ('prod', 'production') THEN billed_cost ELSE 0 END), 0.0) AS prod_cost,
                COALESCE(SUM(CASE WHEN LOWER(environment) IN ('dev', 'development') THEN line_item_count ELSE 0 END), 0)::BIGINT AS dev_rows
            FROM mart_cloud_spend
            WHERE dataset_scope = ?
            """,
            [scope],
        ).fetchone()
        dev_cost, prod_cost, dev_rows = float(dev_row[0]), float(dev_row[1]), int(dev_row[2])
        if dev_rows > 0 and dev_cost > 0:
            recommendations.append(
                {
                    "id": "REC-DEV-ENV",
                    "category": "Non-Production Environment Governance",
                    "problem_identified": (
                        f"Resources tagged environment='dev' incurred ${dev_cost:,.2f} across {dev_rows:,} billing line items "
                        f"(compared to ${prod_cost:,.2f} tagged 'prod')."
                    ),
                    "affected_resource_or_service": "Resources tagged environment='dev'",
                    "current_expenditure": round(dev_cost, 4),
                    "supporting_evidence": (
                        "Observed directly from FOCUS Tags JSON 'environment' key in mart_cloud_spend."
                    ),
                    "recommended_action": (
                        "Evaluate non-production auto-shutdown schedules (nights/weekends) and idle instance cleanup; "
                        "savings are not estimated automatically because runtime utilization schedules are not present."
                    ),
                    "estimated_savings": None,
                    "calculation_methodology": "SUM(billed_cost) WHERE LOWER(environment) IN ('dev', 'development').",
                    "confidence_level": "Medium (tag-verified spend; utilization telemetry unavailable)",
                }
            )

        # 5. Tagging & Resource Attribution Governance
        untagged_row = con.execute(
            """
            SELECT
                SUM(CASE WHEN environment = 'Untagged' THEN line_item_count ELSE 0 END)::BIGINT AS untagged_rows,
                SUM(line_item_count)::BIGINT AS total_rows,
                SUM(CASE WHEN environment = 'Untagged' THEN ABS(billed_cost) ELSE 0 END) AS untagged_abs_volume
            FROM mart_cloud_spend
            WHERE dataset_scope = ?
            """,
            [scope],
        ).fetchone()
        untagged_rows, total_rows, untagged_abs = (
            int(untagged_row[0] or 0),
            int(untagged_row[1] or 0),
            float(untagged_row[2] or 0.0),
        )
        if total_rows > 0 and (untagged_rows / total_rows) >= 0.01:
            pct_untagged = round((untagged_rows / total_rows) * 100.0, 2)
            recommendations.append(
                {
                    "id": "REC-TAGGING-GOV",
                    "category": "Cost Allocation & Tagging Coverage",
                    "problem_identified": (
                        f"{untagged_rows:,} of {total_rows:,} billing records ({pct_untagged}%) lack an 'environment' tag "
                        f"(representing ${untagged_abs:,.2f} in gross absolute billing volume)."
                    ),
                    "affected_resource_or_service": "Untagged cloud billing line items",
                    "current_expenditure": round(untagged_abs, 4),
                    "supporting_evidence": "Computed from mart_cloud_spend WHERE environment = 'Untagged'.",
                    "recommended_action": (
                        "Enforce mandatory FinOps tagging policies (environment, business_unit, application) to improve chargeback/showback accuracy."
                    ),
                    "estimated_savings": None,
                    "calculation_methodology": "untagged_line_items / total_line_items * 100.",
                    "confidence_level": "High (direct metadata audit)",
                }
            )
    finally:
        con.close()

    return {
        "dataset_scope": scope,
        "recommendation_count": len(recommendations),
        "unavailable_rule_categories": [
            {
                "category": "CPU/Memory Idle Rightsizing",
                "reason": "Requires runtime CPU, memory, and disk IOPS utilization metrics not present in cloud billing exports.",
            }
        ],
        "recommendations": recommendations,
    }
