"""Deployment Impact Analysis module comparing pre- vs post-deployment cost & telemetry.

Important scientific/FinOps discipline:
- Compares before-and-after expenditure, user activity, API calls, and cost per
  active/premium user around observed deployment dates.
- Explicitly presents findings as observed temporal associations rather than
  claiming causal proof unless runtime/request-level attribution exists.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import duckdb
import pandas as pd

from analytics.duckdb.queries import DUCKDB_PATH, resolve_scope


def _connect(db_path: Path = DUCKDB_PATH) -> duckdb.DuckDBPyConnection:
    if not db_path.exists():
        raise FileNotFoundError(
            f"DuckDB database not found at {db_path}. Run Phase 4 dbt pipeline first."
        )
    return duckdb.connect(str(db_path), read_only=True)


def list_deployment_events(
    dataset: Optional[str] = None,
    db_path: Path = DUCKDB_PATH,
) -> List[Dict[str, Any]]:
    """Return clearly labelled demonstration deployment events for the dataset scope."""
    scope = resolve_scope(dataset)
    con = _connect(db_path)
    try:
        rel = con.execute(
            """
            SELECT
                deployment_id,
                dataset_scope,
                deployment_date::VARCHAR AS deployment_date,
                service_name,
                environment,
                release_version,
                description,
                is_demonstration_data
            FROM stg_deployment_events
            WHERE dataset_scope = ?
            ORDER BY deployment_date
            """,
            [scope],
        )
        cols = [d[0] for d in rel.description]
        return [dict(zip(cols, r)) for r in rel.fetchall()]
    finally:
        con.close()


def analyze_deployment_impact(
    dataset: str = "focus_sample_100k",
    deployment_date: Optional[str] = None,
    window_days: int = 5,
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Compare cloud cost and demo user activity before vs after a deployment date."""
    scope = resolve_scope(dataset)
    events = list_deployment_events(scope, db_path=db_path)

    selected_event: Optional[Dict[str, Any]] = None
    if deployment_date is None and events:
        selected_event = events[0]
        deployment_date = selected_event["deployment_date"]
    elif deployment_date is not None:
        for ev in events:
            if ev["deployment_date"] == deployment_date:
                selected_event = ev
                break

    if not deployment_date:
        return {
            "dataset_scope": scope,
            "status": "unavailable",
            "message": "No deployment date provided or found for this dataset scope.",
        }

    deploy_ts = pd.to_datetime(deployment_date)
    pre_start = (deploy_ts - pd.Timedelta(days=window_days)).strftime("%Y-%m-%d")
    pre_end = (deploy_ts - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    post_start = deploy_ts.strftime("%Y-%m-%d")
    post_end = (deploy_ts + pd.Timedelta(days=window_days - 1)).strftime("%Y-%m-%d")

    con = _connect(db_path)
    try:
        rel = con.execute(
            """
            SELECT
                charge_date::VARCHAR AS charge_date,
                total_billed_cost,
                total_effective_cost,
                gross_usage_billed_cost,
                premium_active_users,
                total_active_users,
                total_api_calls,
                cost_per_premium_user,
                cost_per_active_user,
                telemetry_is_demonstration
            FROM unit_economics
            WHERE dataset_scope = ?
              AND charge_date BETWEEN CAST(? AS DATE) AND CAST(? AS DATE)
            ORDER BY charge_date
            """,
            [scope, pre_start, post_end],
        )
        cols = [d[0] for d in rel.description]
        rows = [dict(zip(cols, r)) for r in rel.fetchall()]

        svc_rel = con.execute(
            """
            SELECT
                provider_name,
                service_name,
                ROUND(SUM(CASE WHEN charge_date < CAST(? AS DATE) THEN billed_cost ELSE 0.0 END), 4) AS pre_cost,
                ROUND(SUM(CASE WHEN charge_date >= CAST(? AS DATE) THEN billed_cost ELSE 0.0 END), 4) AS post_cost
            FROM fact_cloud_cost
            WHERE dataset_scope = ?
              AND charge_date BETWEEN CAST(? AS DATE) AND CAST(? AS DATE)
            GROUP BY 1, 2
            ORDER BY ABS(post_cost - pre_cost) DESC
            LIMIT 12
            """,
            [post_start, post_start, scope, pre_start, post_end],
        )
        svc_cols = [d[0] for d in svc_rel.description]
        svc_rows = [dict(zip(svc_cols, r)) for r in svc_rel.fetchall()]

        res_rel = con.execute(
            """
            SELECT
                provider_name,
                service_name,
                resource_id,
                ROUND(SUM(CASE WHEN charge_date < CAST(? AS DATE) THEN billed_cost ELSE 0.0 END), 4) AS pre_cost,
                ROUND(SUM(CASE WHEN charge_date >= CAST(? AS DATE) THEN billed_cost ELSE 0.0 END), 4) AS post_cost
            FROM fact_cloud_cost
            WHERE dataset_scope = ?
              AND has_resource_id = TRUE
              AND charge_date BETWEEN CAST(? AS DATE) AND CAST(? AS DATE)
            GROUP BY 1, 2, 3
            ORDER BY ABS(post_cost - pre_cost) DESC
            LIMIT 12
            """,
            [post_start, post_start, scope, pre_start, post_end],
        )
        res_cols = [d[0] for d in res_rel.description]
        res_rows = [dict(zip(res_cols, r)) for r in res_rel.fetchall()]
    finally:
        con.close()

    for item in svc_rows + res_rows:
        pre_c = float(item["pre_cost"] or 0.0)
        post_c = float(item["post_cost"] or 0.0)
        item["cost_diff"] = round(post_c - pre_c, 4)
        item["pct_change"] = round(((post_c - pre_c) / abs(pre_c)) * 100.0, 2) if abs(pre_c) > 1e-6 else None

    pre_rows = [r for r in rows if r["charge_date"] < post_start]
    post_rows = [r for r in rows if r["charge_date"] >= post_start]

    if not pre_rows or not post_rows:
        return {
            "dataset_scope": scope,
            "status": "insufficient_window",
            "deployment_date": deployment_date,
            "selected_event": selected_event,
            "available_events": events,
            "message": f"Insufficient observations before ({len(pre_rows)}) or after ({len(post_rows)}) {deployment_date}.",
        }

    def _agg(bucket: List[Dict[str, Any]]) -> Dict[str, Any]:
        days = len(bucket)
        billed_sum = sum(float(r["total_billed_cost"] or 0.0) for r in bucket)
        eff_sum = sum(float(r["total_effective_cost"] or 0.0) for r in bucket)
        gross_sum = sum(float(r["gross_usage_billed_cost"] or 0.0) for r in bucket)
        avg_daily_billed = billed_sum / days
        avg_daily_gross = gross_sum / days

        tel_days = [r for r in bucket if r.get("total_active_users")]
        avg_dau = (
            sum(float(r["total_active_users"]) for r in tel_days) / len(tel_days)
            if tel_days
            else None
        )
        avg_prem = (
            sum(float(r["premium_active_users"]) for r in tel_days) / len(tel_days)
            if tel_days
            else None
        )
        avg_api = (
            sum(float(r["total_api_calls"]) for r in tel_days) / len(tel_days)
            if tel_days
            else None
        )
        avg_cpu = (
            sum(float(r["cost_per_active_user"]) for r in tel_days if r["cost_per_active_user"] is not None)
            / len(tel_days)
            if tel_days
            else None
        )
        avg_cppu = (
            sum(float(r["cost_per_premium_user"]) for r in tel_days if r["cost_per_premium_user"] is not None)
            / len(tel_days)
            if tel_days
            else None
        )
        return {
            "days": days,
            "total_billed_cost": round(billed_sum, 4),
            "total_effective_cost": round(eff_sum, 4),
            "avg_daily_billed_cost": round(avg_daily_billed, 4),
            "avg_daily_gross_usage_cost": round(avg_daily_gross, 4),
            "avg_daily_active_users": round(avg_dau, 1) if avg_dau is not None else None,
            "avg_daily_premium_users": round(avg_prem, 1) if avg_prem is not None else None,
            "avg_daily_api_calls": round(avg_api, 0) if avg_api is not None else None,
            "avg_cost_per_active_user": round(avg_cpu, 6) if avg_cpu is not None else None,
            "avg_cost_per_premium_user": round(avg_cppu, 6) if avg_cppu is not None else None,
        }

    pre = _agg(pre_rows)
    post = _agg(post_rows)

    def _pct_change(before: Optional[float], after: Optional[float]) -> Optional[float]:
        if before is None or after is None or abs(before) <= 1e-9:
            return None
        return round(((after - before) / abs(before)) * 100.0, 2)

    changes = {
        "avg_daily_billed_cost_pct": _pct_change(pre["avg_daily_billed_cost"], post["avg_daily_billed_cost"]),
        "avg_daily_gross_usage_pct": _pct_change(pre["avg_daily_gross_usage_cost"], post["avg_daily_gross_usage_cost"]),
        "avg_daily_active_users_pct": _pct_change(pre["avg_daily_active_users"], post["avg_daily_active_users"]),
        "avg_daily_api_calls_pct": _pct_change(pre["avg_daily_api_calls"], post["avg_daily_api_calls"]),
        "avg_cost_per_active_user_pct": _pct_change(pre["avg_cost_per_active_user"], post["avg_cost_per_active_user"]),
        "avg_cost_per_premium_user_pct": _pct_change(pre["avg_cost_per_premium_user"], post["avg_cost_per_premium_user"]),
    }

    cost_delta = changes["avg_daily_billed_cost_pct"]
    direction = "increased" if (cost_delta or 0) > 0 else "decreased"
    summary_text = (
        f"Observed temporal association around {deployment_date} (±{window_days}-day window): "
        f"average daily billed cost {direction} by {cost_delta:+.2f}% "
        f"(${pre['avg_daily_billed_cost']:.2f}/day before vs ${post['avg_daily_billed_cost']:.2f}/day after). "
        if cost_delta is not None
        else f"Compared {len(pre_rows)} days before and {len(post_rows)} days after {deployment_date}."
    )

    top_svc_inc = next((s for s in svc_rows if s["cost_diff"] > 0), svc_rows[0] if svc_rows else None)
    top_res_inc = next((r for r in res_rows if r["cost_diff"] > 0), res_rows[0] if res_rows else None)
    investigations: List[str] = []
    if top_svc_inc:
        investigations.append(
            f"Inspect {top_svc_inc['service_name']} ({top_svc_inc['provider_name']}) for post-deployment "
            f"SKU/quantity changes (delta: ${top_svc_inc['cost_diff']:+.4f} between windows)."
        )
    if top_res_inc:
        investigations.append(
            f"Audit resource '{top_res_inc['resource_id']}' ({top_res_inc['service_name']}) "
            f"for autoscaling, memory/CPU tiering, or retention shifts (delta: ${top_res_inc['cost_diff']:+.4f})."
        )
    investigations.append(
        "Compare BilledCost vs EffectiveCost and verify whether commitment coverage or credits shifted independently of the release."
    )

    return {
        "dataset_scope": scope,
        "status": "completed",
        "deployment_date": deployment_date,
        "window_days": window_days,
        "pre_window": f"{pre_start} to {pre_end}",
        "post_window": f"{post_start} to {post_end}",
        "selected_event": selected_event,
        "available_events": events,
        "before": pre,
        "after": post,
        "percentage_changes": changes,
        "service_changes": svc_rows,
        "resource_changes": res_rows,
        "investigation_recommendations": investigations,
        "daily_series": rows,
        "telemetry_is_demonstration": True,
        "observed_association_summary": summary_text,
        "causal_caveat": (
            "IMPORTANT: Coinciding cost and activity changes represent an observed temporal "
            "association only. A deployment date occurring before a cost shift does NOT prove "
            "causation without service-level trace/resource utilization proof. User activity and "
            "deployment events are clearly labelled demonstration telemetry."
        ),
    }


def build_40pct_cost_per_customer_demo_scenario(
    dataset: str = "focus_sample_100k",
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Build a clearly labelled demonstration scenario where a deployment increases
    cost per customer by +40.0% relative to the dataset's observed baseline.

    Explicitly marked as a simulated demonstration scenario — NEVER presented as a real finding.
    """
    scope = resolve_scope(dataset)
    events = list_deployment_events(scope, db_path=db_path)
    base_date = events[0]["deployment_date"] if events else None
    base_impact = (
        analyze_deployment_impact(scope, deployment_date=base_date, window_days=5, db_path=db_path)
        if base_date
        else {}
    )

    if base_impact.get("status") == "completed":
        pre = dict(base_impact["before"])
        svc_base = base_impact.get("service_changes", [])[:5]
    else:
        pre = {
            "days": 5,
            "total_billed_cost": 250.0,
            "avg_daily_billed_cost": 50.0,
            "avg_daily_active_users": 2000.0,
            "avg_daily_premium_users": 550.0,
            "avg_daily_api_calls": 140000.0,
            "avg_cost_per_active_user": 0.025,
            "avg_cost_per_premium_user": 0.045,
        }
        svc_base = []

    base_daily = max(abs(float(pre.get("avg_daily_billed_cost") or 50.0)), 1.0)
    base_dau = float(pre.get("avg_daily_active_users") or 2000.0)
    base_prem = float(pre.get("avg_daily_premium_users") or 550.0)
    base_api = float(pre.get("avg_daily_api_calls") or 140000.0)
    base_cpau = float(pre.get("avg_cost_per_active_user") or (base_daily / base_dau))
    base_cppu = float(pre.get("avg_cost_per_premium_user") or (base_daily * 0.65 / base_prem))

    # +40.0% cost per customer with flat active user count
    post_daily = round(base_daily * 1.40, 4)
    post_cpau = round(base_cpau * 1.40, 6)
    post_cppu = round(base_cppu * 1.40, 6)

    after = {
        "days": pre.get("days", 5),
        "total_billed_cost": round(post_daily * int(pre.get("days", 5)), 4),
        "avg_daily_billed_cost": post_daily,
        "avg_daily_active_users": base_dau,
        "avg_daily_premium_users": base_prem,
        "avg_daily_api_calls": round(base_api * 1.05, 0),
        "avg_cost_per_active_user": post_cpau,
        "avg_cost_per_premium_user": post_cppu,
    }

    sim_services = []
    for i, s in enumerate(svc_base):
        pre_c = float(s.get("pre_cost") or 0.0)
        mult = 1.45 if i == 0 else 1.38
        post_c = round(pre_c * mult, 4)
        sim_services.append(
            {
                "provider_name": s["provider_name"],
                "service_name": s["service_name"],
                "pre_cost": round(pre_c, 4),
                "post_cost": post_c,
                "cost_diff": round(post_c - pre_c, 4),
                "pct_change": round((mult - 1.0) * 100.0, 2),
            }
        )

    return {
        "dataset_scope": scope,
        "status": "completed",
        "is_demonstration_scenario": True,
        "scenario_title": "Demonstration Scenario: +40% Cost per Customer Post-Deployment",
        "scenario_disclosure": (
            "DEMONSTRATION SCENARIO ONLY: Models a hypothetical +40.0% post-deployment increase "
            "in Cost per Active User and Cost per Premium User over the dataset's observed baseline "
            "to demonstrate FinOps unit-economics regression triage. This is NOT a real billing finding."
        ),
        "deployment_date": base_date or "2024-09-15",
        "before": pre,
        "after": after,
        "percentage_changes": {
            "avg_daily_billed_cost_pct": 40.0,
            "avg_daily_active_users_pct": 0.0,
            "avg_daily_api_calls_pct": 5.0,
            "avg_cost_per_active_user_pct": 40.0,
            "avg_cost_per_premium_user_pct": 40.0,
        },
        "service_changes": sim_services,
        "investigation_recommendations": [
            "Check recent container/VM autoscaler min-replica or instance-type changes (e.g., over-provisioned compute post-release).",
            "Inspect per-request retries, N+1 database queries, or uncached API calls raising infrastructure spend without matching user growth.",
            "Compare Cost per API Call and Cost per Active User before rollback or rightsizing decisions; temporal order alone does not prove causation.",
        ],
    }
