"""Unit Economics Engine powered by DuckDB dbt marts.

Rules enforced:
- Every calculation uses genuine records from one isolated dataset_scope.
- Quantities are grouped strictly by matching ConsumedUnit (never summing GB + Hours).
- Zero/negative denominators are explicitly excluded from rate division and logged.
- Unavailable business/telemetry metrics (Cost per Active User, Premium User) are
  labeled 'unavailable' with missing requirements — never fabricated or shown as 0.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import duckdb

from analytics.duckdb.queries import DUCKDB_PATH, resolve_scope


GB_MONTH_UNITS = ("GB-Months", "GB/Month", "GB Month", "GB Months")
REQUEST_UNITS = ("Requests", "API Requests")
VCPU_HOUR_UNITS = ("vCPU-Hours",)


def _connect(db_path: Path = DUCKDB_PATH) -> duckdb.DuckDBPyConnection:
    if not db_path.exists():
        raise FileNotFoundError(
            f"DuckDB database not found at {db_path}. Run Phase 4 dbt pipeline first."
        )
    return duckdb.connect(str(db_path), read_only=True)


def _safe_divide(numerator: float, denominator: float) -> Optional[float]:
    if denominator is None or abs(denominator) <= 1e-12:
        return None
    return float(numerator / denominator)


def query_unit_breakdown(
    dataset: Optional[str] = None,
    limit: int = 20,
    db_path: Path = DUCKDB_PATH,
) -> List[Dict[str, Any]]:
    """Compute cost per unit strictly grouped by matching consumed_unit (positive qty only)."""
    scope = resolve_scope(dataset)
    con = _connect(db_path)
    try:
        rel = con.execute(
            """
            SELECT
                consumed_unit,
                SUM(line_item_count)::BIGINT AS total_rows,
                SUM(CASE WHEN consumed_quantity > 0 THEN line_item_count ELSE 0 END)::BIGINT AS positive_qty_rows,
                SUM(CASE WHEN consumed_quantity <= 0 THEN line_item_count ELSE 0 END)::BIGINT AS excluded_nonpositive_rows,
                ROUND(SUM(CASE WHEN consumed_quantity > 0 THEN billed_cost ELSE 0 END), 6) AS billed_cost_positive_qty,
                ROUND(SUM(CASE WHEN consumed_quantity > 0 THEN effective_cost ELSE 0 END), 6) AS effective_cost_positive_qty,
                ROUND(SUM(CASE WHEN consumed_quantity > 0 THEN consumed_quantity ELSE 0 END), 6) AS total_positive_quantity
            FROM mart_unit_economics
            WHERE dataset_scope = ?
            GROUP BY 1
            HAVING SUM(CASE WHEN consumed_quantity > 0 THEN consumed_quantity ELSE 0 END) > 0
            ORDER BY total_rows DESC
            LIMIT ?
            """,
            [scope, limit],
        )
        cols = [d[0] for d in rel.description]
        rows = [dict(zip(cols, r)) for r in rel.fetchall()]
    finally:
        con.close()

    for row in rows:
        qty = float(row["total_positive_quantity"])
        billed = float(row["billed_cost_positive_qty"])
        eff = float(row["effective_cost_positive_qty"])
        row["billed_cost_per_unit"] = round(billed / qty, 8) if qty > 0 else None
        row["effective_cost_per_unit"] = round(eff / qty, 8) if qty > 0 else None
    return rows


def query_daily_unit_trends(
    dataset: Optional[str] = None,
    unit_group: str = "gb_month",
    db_path: Path = DUCKDB_PATH,
) -> List[Dict[str, Any]]:
    """Return daily cost-per-unit trend for 'gb_month' or 'hours' on positive-quantity rows."""
    scope = resolve_scope(dataset)
    units = GB_MONTH_UNITS if unit_group == "gb_month" else ("Hours",)
    placeholders = ", ".join(["?"] * len(units))
    con = _connect(db_path)
    try:
        rel = con.execute(
            f"""
            SELECT
                charge_date::VARCHAR AS charge_date,
                ROUND(SUM(billed_cost), 6) AS billed_cost,
                ROUND(SUM(effective_cost), 6) AS effective_cost,
                ROUND(SUM(consumed_quantity), 6) AS consumed_quantity,
                SUM(line_item_count)::BIGINT AS line_items
            FROM mart_unit_economics
            WHERE dataset_scope = ?
              AND consumed_unit IN ({placeholders})
              AND consumed_quantity > 0
            GROUP BY 1
            HAVING SUM(consumed_quantity) > 0
            ORDER BY 1
            """,
            [scope, *units],
        )
        cols = [d[0] for d in rel.description]
        rows = [dict(zip(cols, r)) for r in rel.fetchall()]
    finally:
        con.close()

    for row in rows:
        qty = float(row["consumed_quantity"])
        row["billed_cost_per_unit"] = round(float(row["billed_cost"]) / qty, 6)
        row["effective_cost_per_unit"] = round(float(row["effective_cost"]) / qty, 6)
    return rows


def _compute_cost_per_resource(scope: str, con: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    row = con.execute(
        """
        SELECT
            COUNT(DISTINCT resource_id) FILTER (WHERE has_resource_id = TRUE) AS attributed_resources,
            COALESCE(SUM(billed_cost) FILTER (WHERE has_resource_id = TRUE), 0.0) AS attributed_billed,
            COALESCE(SUM(effective_cost) FILTER (WHERE has_resource_id = TRUE), 0.0) AS attributed_effective,
            COALESCE(SUM(billed_cost) FILTER (WHERE has_resource_id = FALSE), 0.0) AS unattributed_billed,
            COALESCE(SUM(line_item_count) FILTER (WHERE has_resource_id = FALSE), 0) AS unattributed_rows
        FROM mart_resource_spend
        WHERE dataset_scope = ?
        """,
        [scope],
    ).fetchone()
    n_res = int(row[0] or 0)
    attr_billed = float(row[1] or 0.0)
    attr_eff = float(row[2] or 0.0)
    unattr_billed = float(row[3] or 0.0)
    unattr_rows = int(row[4] or 0)

    val = _safe_divide(attr_billed, float(n_res))
    val_eff = _safe_divide(attr_eff, float(n_res))
    return {
        "metric_id": "cost_per_resource",
        "label": "Cost per Attributed Resource",
        "status": "available" if val is not None else "unavailable",
        "value": round(val, 6) if val is not None else None,
        "effective_value": round(val_eff, 6) if val_eff is not None else None,
        "unit": "USD / resource",
        "formula": "SUM(billed_cost WHERE ResourceId IS NOT NULL) / COUNT(DISTINCT ResourceId)",
        "source_columns": ["mart_resource_spend.billed_cost", "mart_resource_spend.resource_id"],
        "calculation_breakdown": {
            "attributed_billed_cost": round(attr_billed, 4),
            "attributed_effective_cost": round(attr_eff, 4),
            "distinct_attributed_resources": n_res,
            "unattributed_billed_cost": round(unattr_billed, 4),
            "unattributed_line_items": unattr_rows,
        },
        "methodology_notes": (
            "Excludes rows without ResourceId from numerator and denominator to avoid attributing "
            "account-level fees/credits to arbitrary resources; unattributed spend is reported separately."
        ),
    }


def _compute_unit_metric(
    scope: str,
    con: duckdb.DuckDBPyConnection,
    metric_id: str,
    label: str,
    unit_values: tuple[str, ...],
    output_unit: str,
    multiplier: float = 1.0,
    status_when_available: str = "available",
    methodology_notes: str = "",
) -> Dict[str, Any]:
    placeholders = ", ".join(["?"] * len(unit_values))
    row = con.execute(
        f"""
        SELECT
            COALESCE(SUM(CASE WHEN consumed_quantity > 0 THEN billed_cost ELSE 0 END), 0.0) AS billed_pos,
            COALESCE(SUM(CASE WHEN consumed_quantity > 0 THEN effective_cost ELSE 0 END), 0.0) AS eff_pos,
            COALESCE(SUM(CASE WHEN consumed_quantity > 0 THEN consumed_quantity ELSE 0 END), 0.0) AS qty_pos,
            COALESCE(SUM(CASE WHEN consumed_quantity > 0 THEN line_item_count ELSE 0 END), 0) AS rows_pos,
            COALESCE(SUM(CASE WHEN consumed_quantity <= 0 THEN line_item_count ELSE 0 END), 0) AS rows_excluded
        FROM mart_unit_economics
        WHERE dataset_scope = ?
          AND consumed_unit IN ({placeholders})
        """,
        [scope, *unit_values],
    ).fetchone()

    billed_pos = float(row[0] or 0.0)
    eff_pos = float(row[1] or 0.0)
    qty_pos = float(row[2] or 0.0)
    rows_pos = int(row[3] or 0)
    rows_excluded = int(row[4] or 0)

    raw_rate = _safe_divide(billed_pos * multiplier, qty_pos)
    eff_rate = _safe_divide(eff_pos * multiplier, qty_pos)

    if rows_pos == 0 or raw_rate is None:
        return {
            "metric_id": metric_id,
            "label": label,
            "status": "unavailable",
            "value": None,
            "effective_value": None,
            "unit": output_unit,
            "formula": f"(SUM(billed_cost) / SUM(consumed_quantity)) * {multiplier:g}",
            "source_columns": [
                "mart_unit_economics.billed_cost",
                "mart_unit_economics.consumed_quantity",
                "mart_unit_economics.consumed_unit",
            ],
            "calculation_breakdown": {
                "matched_units": list(unit_values),
                "positive_qty_rows": rows_pos,
                "excluded_nonpositive_qty_rows": rows_excluded,
            },
            "methodology_notes": (
                f"Unavailable for scope '{scope}': no positive-quantity rows match units {list(unit_values)}."
            ),
        }

    return {
        "metric_id": metric_id,
        "label": label,
        "status": status_when_available,
        "value": round(raw_rate, 6),
        "effective_value": round(eff_rate, 6) if eff_rate is not None else None,
        "unit": output_unit,
        "formula": f"(SUM(billed_cost) / SUM(consumed_quantity)) * {multiplier:g} WHERE consumed_unit IN {list(unit_values)} AND consumed_quantity > 0",
        "source_columns": [
            "mart_unit_economics.billed_cost",
            "mart_unit_economics.effective_cost",
            "mart_unit_economics.consumed_quantity",
            "mart_unit_economics.consumed_unit",
        ],
        "calculation_breakdown": {
            "matched_units": list(unit_values),
            "numerator_billed_cost": round(billed_pos, 4),
            "numerator_effective_cost": round(eff_pos, 4),
            "denominator_consumed_quantity": round(qty_pos, 4),
            "positive_qty_rows": rows_pos,
            "excluded_nonpositive_qty_rows": rows_excluded,
        },
        "methodology_notes": methodology_notes,
    }


def _compute_cost_growth(scope: str, con: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    rows = con.execute(
        """
        SELECT
            charge_date::VARCHAR AS charge_date,
            total_billed_cost,
            gross_usage_billed_cost
        FROM int_daily_cost_summary
        WHERE dataset_scope = ? AND is_contiguous_window = TRUE
        ORDER BY charge_date
        """,
        [scope],
    ).fetchall()

    if len(rows) < 2:
        return {
            "metric_id": "cloud_cost_growth",
            "label": "Period-over-Period Cloud Cost Growth",
            "status": "unavailable",
            "value": None,
            "unit": "%",
            "methodology_notes": "Fewer than 2 contiguous daily observations available.",
        }

    mid = len(rows) // 2
    first_half = rows[:mid]
    second_half = rows[mid:]
    prev_sum = sum(float(r[1]) for r in first_half)
    curr_sum = sum(float(r[1]) for r in second_half)
    prev_gross = sum(float(r[2]) for r in first_half)
    curr_gross = sum(float(r[2]) for r in second_half)

    # Guard against zero or negative base period
    net_growth = (
        ((curr_sum - prev_sum) / prev_sum) * 100.0 if prev_sum > 1e-6 else None
    )
    gross_growth = (
        ((curr_gross - prev_gross) / prev_gross) * 100.0 if prev_gross > 1e-6 else None
    )

    daily_growth_series: List[Dict[str, Any]] = []
    for i in range(1, len(rows)):
        prev_d, prev_v, _ = rows[i - 1]
        curr_d, curr_v, _ = rows[i]
        pct = None
        note = "ok"
        if float(prev_v) > 1e-6:
            pct = round(((float(curr_v) - float(prev_v)) / float(prev_v)) * 100.0, 2)
        elif float(prev_v) <= 0:
            note = "skipped_nonpositive_previous_day_cost"
        daily_growth_series.append(
            {
                "charge_date": curr_d,
                "previous_date": prev_d,
                "previous_cost": round(float(prev_v), 4),
                "current_cost": round(float(curr_v), 4),
                "pct_change": pct,
                "status": note,
            }
        )

    return {
        "metric_id": "cloud_cost_growth",
        "label": "Half-Period Cloud Cost Growth (Second Half vs First Half)",
        "status": "available" if net_growth is not None else "partial",
        "value": round(net_growth, 2) if net_growth is not None else None,
        "gross_usage_growth_pct": round(gross_growth, 2) if gross_growth is not None else None,
        "unit": "%",
        "formula": "((Second_Half_Billed - First_Half_Billed) / First_Half_Billed) * 100",
        "source_columns": ["int_daily_cost_summary.charge_date", "int_daily_cost_summary.total_billed_cost"],
        "calculation_breakdown": {
            "first_half_window": f"{first_half[0][0]} to {first_half[-1][0]} ({len(first_half)} days)",
            "second_half_window": f"{second_half[0][0]} to {second_half[-1][0]} ({len(second_half)} days)",
            "first_half_billed_cost": round(prev_sum, 4),
            "second_half_billed_cost": round(curr_sum, 4),
            "first_half_gross_usage_cost": round(prev_gross, 4),
            "second_half_gross_usage_cost": round(curr_gross, 4),
        },
        "daily_growth_series": daily_growth_series,
        "methodology_notes": (
            "Computed strictly across contiguous daily observations. Individual days following a "
            "negative net-credit day have pct_change=null to prevent misleading sign flips."
        ),
    }


def compute_unit_economics_summary(
    dataset: Optional[str] = None, db_path: Path = DUCKDB_PATH
) -> Dict[str, Any]:
    """Compute all supported and explicitly labeled unavailable unit economics metrics."""
    scope = resolve_scope(dataset)
    con = _connect(db_path)
    try:
        cost_per_resource = _compute_cost_per_resource(scope, con)
        cost_per_gb_month = _compute_unit_metric(
            scope,
            con,
            metric_id="cost_per_gb_month",
            label="Cost per GB-Month",
            unit_values=GB_MONTH_UNITS,
            output_unit="USD / GB-Month",
            multiplier=1.0,
            methodology_notes="Computed from storage rows measured in GB-Months / GB/Month with positive consumed quantity.",
        )
        cost_per_1k_requests = _compute_unit_metric(
            scope,
            con,
            metric_id="cost_per_1k_requests",
            label="Cost per 1,000 Cloud-Metered Requests",
            unit_values=REQUEST_UNITS,
            output_unit="USD / 1,000 requests",
            multiplier=1000.0,
            status_when_available="partial",
            methodology_notes=(
                "Computed strictly from cloud-metered billing units ('Requests', 'API Requests'). "
                "Does NOT represent end-user application API gateway telemetry."
            ),
        )
        cost_per_vcpu_hour = _compute_unit_metric(
            scope,
            con,
            metric_id="cost_per_vcpu_hour",
            label="Cost per vCPU-Hour",
            unit_values=VCPU_HOUR_UNITS,
            output_unit="USD / vCPU-Hour",
            multiplier=1.0,
            methodology_notes="Computed strictly from rows billed in 'vCPU-Hours' with positive quantity.",
        )
        cost_growth = _compute_cost_growth(scope, con)
    finally:
        con.close()

    cost_per_active_user = {
        "metric_id": "cost_per_active_user",
        "label": "Cost per Active User",
        "status": "unavailable",
        "value": None,
        "unit": "USD / active user",
        "formula": "Allocated Cloud Expenditure / Genuine Active Users",
        "source_columns": [],
        "calculation_breakdown": {},
        "methodology_notes": (
            "Unavailable: Secondary cloud billing datasets do not include genuine Daily/Monthly "
            "Active User telemetry for the same organization and billing period. Never fabricated."
        ),
    }
    cost_per_premium_user = {
        "metric_id": "cost_per_premium_user",
        "label": "Cost per Premium User",
        "status": "unavailable",
        "value": None,
        "unit": "USD / premium user",
        "formula": "Allocated Cloud Expenditure / Genuine Premium Users",
        "source_columns": [],
        "calculation_breakdown": {},
        "methodology_notes": (
            "Unavailable: Secondary cloud billing datasets do not include genuine paid/premium "
            "subscriber counts for the same organization and billing period. Never fabricated."
        ),
    }

    unit_breakdown = query_unit_breakdown(scope, limit=20, db_path=db_path)
    gb_month_trends = query_daily_unit_trends(scope, unit_group="gb_month", db_path=db_path)
    hour_trends = query_daily_unit_trends(scope, unit_group="hours", db_path=db_path)

    return {
        "dataset_scope": scope,
        "metrics": [
            cost_per_resource,
            cost_per_gb_month,
            cost_per_vcpu_hour,
            cost_per_1k_requests,
            cost_growth,
            cost_per_active_user,
            cost_per_premium_user,
        ],
        "unit_breakdown": unit_breakdown,
        "daily_trends": {
            "gb_month": gb_month_trends,
            "hours": hour_trends,
        },
    }


def compute_telemetry_unit_economics(
    dataset: str = "focus_sample_100k",
    allocation_method: str = "usage_based",
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Compute Cost per Premium User, Cost per Active User, and Cost per API Call
    by integrating standardized billing costs with clearly labelled demonstration telemetry.

    Supports three transparent allocation methods:
    - 'usage_based': allocates daily cost by Premium vs Free API call share.
    - 'direct': allocates tagged 'prod' environment cost directly to Premium tier
      when environment tags exist (falling back to usage_based on untagged datasets).
    - 'equal': clearly labelled 50/50 equal split fallback.
    """
    if allocation_method not in {"usage_based", "direct", "equal"}:
        raise ValueError("allocation_method must be 'usage_based', 'direct', or 'equal'.")

    scope = resolve_scope(dataset)
    con = _connect(db_path)
    try:
        rel = con.execute(
            """
            SELECT
                charge_date::VARCHAR AS charge_date,
                billing_month::VARCHAR AS billing_month,
                total_billed_cost,
                total_effective_cost,
                premium_active_users,
                free_active_users,
                total_active_users,
                premium_api_calls,
                free_api_calls,
                total_api_calls,
                total_storage_gb,
                total_compute_usage,
                telemetry_is_demonstration
            FROM unit_economics
            WHERE dataset_scope = ?
              AND total_active_users IS NOT NULL
              AND total_active_users > 0
            ORDER BY charge_date
            """,
            [scope],
        )
        cols = [d[0] for d in rel.description]
        daily_rows = [dict(zip(cols, r)) for r in rel.fetchall()]

        # If direct allocation requested, check daily tagged 'prod' spend
        prod_by_date: Dict[str, float] = {}
        if allocation_method == "direct":
            prod_rows = con.execute(
                """
                SELECT charge_date::VARCHAR, COALESCE(SUM(billed_cost), 0.0)
                FROM mart_cloud_spend
                WHERE dataset_scope = ? AND LOWER(environment) IN ('prod', 'production')
                GROUP BY 1
                """,
                [scope],
            ).fetchall()
            prod_by_date = {str(r[0]): float(r[1]) for r in prod_rows}
    finally:
        con.close()

    if not daily_rows:
        return {
            "dataset_scope": scope,
            "status": "unavailable",
            "allocation_method": allocation_method,
            "telemetry_is_demonstration": True,
            "message": "No matching telemetry rows found for this dataset scope.",
            "daily_series": [],
            "monthly_summary": [],
        }

    total_cost_pool = 0.0
    total_prem_alloc = 0.0
    total_free_alloc = 0.0
    total_prem_users = 0
    total_active_users = 0
    total_api_calls = 0
    direct_used_days = 0

    enriched_daily: List[Dict[str, Any]] = []
    for row in daily_rows:
        day_cost = float(row["total_billed_cost"] or 0.0)
        prem_u = int(row["premium_active_users"] or 0)
        free_u = int(row["free_active_users"] or 0)
        tot_u = int(row["total_active_users"] or 0)
        prem_api = int(row["premium_api_calls"] or 0)
        tot_api = int(row["total_api_calls"] or 0)

        if allocation_method == "equal":
            prem_cost = day_cost * 0.5
            free_cost = day_cost - prem_cost
            method_label = "Equal Split Fallback (50% Premium / 50% Non-Premium)"
        elif allocation_method == "direct" and prod_by_date.get(row["charge_date"], 0.0) != 0.0:
            prod_cost = prod_by_date[row["charge_date"]]
            # Guard against prod_cost exceeding or flipping sign vs net day_cost
            if 0 <= prod_cost <= max(day_cost, 0.0):
                prem_cost = prod_cost
                free_cost = day_cost - prem_cost
                method_label = "Direct (Tagged 'prod' Environment -> Premium Tier)"
                direct_used_days += 1
            else:
                share = (prem_api / tot_api) if tot_api > 0 else 0.5
                prem_cost = day_cost * share
                free_cost = day_cost - prem_cost
                method_label = "Usage-Based Fallback (API Share; net credits offset prod)"
        else:
            share = (prem_api / tot_api) if tot_api > 0 else 0.5
            prem_cost = day_cost * share
            free_cost = day_cost - prem_cost
            method_label = (
                "Usage-Based (Premium API Call Share)"
                if allocation_method == "usage_based"
                else "Usage-Based Fallback (No 'prod' tags in dataset)"
            )

        cppu = _safe_divide(prem_cost, float(prem_u))
        cpau = _safe_divide(day_cost, float(tot_u))
        cpapi = _safe_divide(day_cost, float(tot_api))

        total_cost_pool += day_cost
        total_prem_alloc += prem_cost
        total_free_alloc += free_cost
        total_prem_users += prem_u
        total_active_users += tot_u
        total_api_calls += tot_api

        enriched_daily.append(
            {
                **row,
                "allocated_premium_cost": round(prem_cost, 6),
                "allocated_non_premium_cost": round(free_cost, 6),
                "cost_per_premium_user": round(cppu, 6) if cppu is not None else None,
                "cost_per_active_user": round(cpau, 6) if cpau is not None else None,
                "cost_per_api_call": round(cpapi, 8) if cpapi is not None else None,
                "allocation_method_applied": method_label,
            }
        )

    # Monthly rollup
    monthly_map: Dict[str, Dict[str, Any]] = {}
    for r in enriched_daily:
        m = r["billing_month"]
        bucket = monthly_map.setdefault(
            m,
            {
                "billing_month": m,
                "days": 0,
                "total_billed_cost": 0.0,
                "allocated_premium_cost": 0.0,
                "allocated_non_premium_cost": 0.0,
                "premium_user_days": 0,
                "active_user_days": 0,
                "total_api_calls": 0,
            },
        )
        bucket["days"] += 1
        bucket["total_billed_cost"] += float(r["total_billed_cost"] or 0.0)
        bucket["allocated_premium_cost"] += float(r["allocated_premium_cost"] or 0.0)
        bucket["allocated_non_premium_cost"] += float(r["allocated_non_premium_cost"] or 0.0)
        bucket["premium_user_days"] += int(r["premium_active_users"] or 0)
        bucket["active_user_days"] += int(r["total_active_users"] or 0)
        bucket["total_api_calls"] += int(r["total_api_calls"] or 0)

    monthly_summary = []
    for m, b in sorted(monthly_map.items()):
        monthly_summary.append(
            {
                "billing_month": m,
                "days": b["days"],
                "total_billed_cost": round(b["total_billed_cost"], 4),
                "allocated_premium_cost": round(b["allocated_premium_cost"], 4),
                "allocated_non_premium_cost": round(b["allocated_non_premium_cost"], 4),
                "avg_daily_cost": round(b["total_billed_cost"] / b["days"], 4),
                "cost_per_premium_user": round(b["allocated_premium_cost"] / b["premium_user_days"], 6)
                if b["premium_user_days"] > 0
                else None,
                "cost_per_active_user": round(b["total_billed_cost"] / b["active_user_days"], 6)
                if b["active_user_days"] > 0
                else None,
                "cost_per_api_call": round(b["total_billed_cost"] / b["total_api_calls"], 8)
                if b["total_api_calls"] > 0
                else None,
            }
        )

    avg_cppu = _safe_divide(total_prem_alloc, float(total_prem_users))
    avg_cpau = _safe_divide(total_cost_pool, float(total_active_users))
    avg_cpapi = _safe_divide(total_cost_pool, float(total_api_calls))
    reconcile_diff = round((total_prem_alloc + total_free_alloc) - total_cost_pool, 6)

    return {
        "dataset_scope": scope,
        "status": "demonstration_telemetry_integrated",
        "telemetry_is_demonstration": True,
        "disclosure": (
            "User activity counts and API call volumes come from the clearly labelled "
            "demonstration telemetry dataset (data/telemetry/demo_user_activity_telemetry.csv). "
            "Billing cost pools come directly from DuckDB real/official secondary datasets."
        ),
        "allocation_method": allocation_method,
        "direct_tagged_days_used": direct_used_days,
        "kpis": {
            "cost_per_premium_user": round(avg_cppu, 6) if avg_cppu is not None else None,
            "cost_per_active_user": round(avg_cpau, 6) if avg_cpau is not None else None,
            "cost_per_api_call": round(avg_cpapi, 8) if avg_cpapi is not None else None,
            "cost_per_1k_api_calls": round(avg_cpapi * 1000.0, 6) if avg_cpapi is not None else None,
            "premium_infrastructure_cost": round(total_prem_alloc, 4),
            "non_premium_infrastructure_cost": round(total_free_alloc, 4),
            "matched_total_cost_pool": round(total_cost_pool, 4),
            "average_daily_spending": round(total_cost_pool / len(enriched_daily), 4),
            "matched_days": len(enriched_daily),
            "avg_daily_premium_users": round(total_prem_users / len(enriched_daily), 1),
            "avg_daily_active_users": round(total_active_users / len(enriched_daily), 1),
        },
        "reconciliation": {
            "allocated_premium_plus_non_premium": round(total_prem_alloc + total_free_alloc, 6),
            "original_matched_cost_pool": round(total_cost_pool, 6),
            "reconciliation_diff": reconcile_diff,
            "is_reconciled": abs(reconcile_diff) < 0.01,
        },
        "daily_series": enriched_daily,
        "monthly_summary": monthly_summary,
    }


def query_cost_allocation_summary(
    dataset: str = "focus_sample_100k",
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Query dbt's cost_allocation mart and verify exact reconciliation with mart_cloud_spend."""
    scope = resolve_scope(dataset)
    con = _connect(db_path)
    try:
        def _run_group(col_expr: str, alias: str) -> List[Dict[str, Any]]:
            rel = con.execute(
                f"""
                SELECT
                    {col_expr} AS {alias},
                    SUM(line_item_count)::BIGINT AS line_items,
                    SUM(distinct_resources)::BIGINT AS resources,
                    ROUND(SUM(billed_cost), 4) AS billed_cost,
                    ROUND(SUM(effective_cost), 4) AS effective_cost,
                    ROUND(SUM(list_cost), 4) AS list_cost
                FROM cost_allocation
                WHERE dataset_scope = ?
                GROUP BY 1
                ORDER BY billed_cost DESC
                """,
                [scope],
            )
            cols = [d[0] for d in rel.description]
            return [dict(zip(cols, r)) for r in rel.fetchall()]

        by_bu = _run_group("business_unit", "business_unit")
        by_team = _run_group("team_cost_center", "team_cost_center")
        by_env = _run_group("environment", "environment")
        by_ownership = _run_group("resource_ownership", "resource_ownership")
        by_method = _run_group("allocation_method", "allocation_method")

        recon_row = con.execute(
            """
            SELECT
                (SELECT ROUND(SUM(billed_cost), 4) FROM cost_allocation WHERE dataset_scope = ?),
                (SELECT ROUND(SUM(billed_cost), 4) FROM mart_cloud_spend WHERE dataset_scope = ?)
            """,
            [scope, scope],
        ).fetchone()
    finally:
        con.close()

    alloc_tot = float(recon_row[0] or 0.0)
    spend_tot = float(recon_row[1] or 0.0)
    return {
        "dataset_scope": scope,
        "by_business_unit": by_bu,
        "by_team_cost_center": by_team,
        "by_environment": by_env,
        "by_resource_ownership": by_ownership,
        "by_allocation_method": by_method,
        "reconciliation": {
            "allocated_billed_cost": alloc_tot,
            "source_billed_cost": spend_tot,
            "diff": round(alloc_tot - spend_tot, 6),
            "is_reconciled": abs(alloc_tot - spend_tot) < 0.01,
        },
    }

