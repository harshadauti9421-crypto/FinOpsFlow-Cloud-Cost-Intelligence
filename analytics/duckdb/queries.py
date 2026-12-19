"""Parameterized DuckDB analytical queries reading dbt mart tables.

Every query is strictly scoped by `dataset_scope` and supports consistent
filtering across provider, environment, service_category, business_unit, and date range.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DUCKDB_PATH = PROJECT_ROOT / "analytics" / "duckdb" / "finopsflow.duckdb"

SUPPORTED_SCOPES = {
    "focus_sample_100k": "focus_sandbox_multi_cloud_anonymized",
    "azure_ea_demo": "microsoft_ea_demo_account",
    "focus_sandbox_multi_cloud_anonymized": "focus_sandbox_multi_cloud_anonymized",
    "microsoft_ea_demo_account": "microsoft_ea_demo_account",
}
DEFAULT_SCOPE = "focus_sandbox_multi_cloud_anonymized"


def resolve_scope(dataset_or_scope: Optional[str]) -> str:
    """Resolve user-facing dataset key or internal scope name safely."""
    if not dataset_or_scope:
        return DEFAULT_SCOPE
    if dataset_or_scope not in SUPPORTED_SCOPES:
        raise ValueError(
            f"Unsupported dataset scope '{dataset_or_scope}'. "
            f"Valid options: {sorted(set(SUPPORTED_SCOPES.keys()))}"
        )
    return SUPPORTED_SCOPES[dataset_or_scope]


def _connect(db_path: Path = DUCKDB_PATH) -> duckdb.DuckDBPyConnection:
    if not db_path.exists():
        raise FileNotFoundError(
            f"DuckDB database not found at {db_path}. Run Phase 4 dbt pipeline first."
        )
    return duckdb.connect(str(db_path), read_only=True)


def _build_where_clause(
    scope: str,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    provider: Optional[str] = None,
    service_category: Optional[str] = None,
    environment: Optional[str] = None,
    business_unit: Optional[str] = None,
    service_name: Optional[str] = None,
    region_name: Optional[str] = None,
    charge_category: Optional[str] = None,
) -> Tuple[str, List[Any]]:
    clauses = ["dataset_scope = ?"]
    params: List[Any] = [scope]
    if date_from:
        clauses.append("charge_date >= CAST(? AS DATE)")
        params.append(date_from)
    if date_to:
        clauses.append("charge_date <= CAST(? AS DATE)")
        params.append(date_to)
    if provider:
        clauses.append("provider_name = ?")
        params.append(provider)
    if service_category:
        clauses.append("service_category = ?")
        params.append(service_category)
    if environment:
        clauses.append("environment = ?")
        params.append(environment)
    if business_unit:
        clauses.append("business_unit = ?")
        params.append(business_unit)
    if service_name:
        clauses.append("service_name = ?")
        params.append(service_name)
    if region_name:
        clauses.append("region_name = ?")
        params.append(region_name)
    if charge_category:
        clauses.append("charge_category = ?")
        params.append(charge_category)
    return " AND ".join(clauses), params


def _fetch_dicts(
    sql: str, params: List[Any], db_path: Path = DUCKDB_PATH
) -> Tuple[List[Dict[str, Any]], float]:
    t0 = time.perf_counter()
    con = _connect(db_path)
    try:
        rel = con.execute(sql, params)
        cols = [d[0] for d in rel.description]
        rows = [dict(zip(cols, row)) for row in rel.fetchall()]
    finally:
        con.close()
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return rows, elapsed_ms


def get_overview_metrics(
    dataset: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    provider: Optional[str] = None,
    service_category: Optional[str] = None,
    environment: Optional[str] = None,
    business_unit: Optional[str] = None,
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Compute filtered total cloud expenditure KPIs from mart_cloud_spend & mart_resource_spend."""
    scope = resolve_scope(dataset)
    where_sql, params = _build_where_clause(
        scope, date_from, date_to, provider, service_category, environment, business_unit
    )
    sql = f"""
        SELECT
            MIN(charge_date)::VARCHAR AS start_date,
            MAX(charge_date)::VARCHAR AS end_date,
            COUNT(DISTINCT charge_date) AS distinct_days,
            COALESCE(SUM(line_item_count), 0)::BIGINT AS total_line_items,
            COUNT(DISTINCT provider_name) AS provider_count,
            COUNT(DISTINCT service_name) AS service_count,
            ROUND(COALESCE(SUM(billed_cost), 0.0), 4) AS total_billed_cost,
            ROUND(COALESCE(SUM(effective_cost), 0.0), 4) AS total_effective_cost,
            ROUND(COALESCE(SUM(list_cost), 0.0), 4) AS total_list_cost,
            ROUND(COALESCE(SUM(contracted_cost), 0.0), 4) AS total_contracted_cost
        FROM mart_cloud_spend
        WHERE {where_sql}
    """
    rows, elapsed_ms = _fetch_dicts(sql, params, db_path=db_path)
    overview = rows[0] if rows else {}

    res_clauses = ["dataset_scope = ?", "has_resource_id = TRUE"]
    res_params: List[Any] = [scope]
    if provider:
        res_clauses.append("provider_name = ?")
        res_params.append(provider)
    if service_category:
        res_clauses.append("service_category = ?")
        res_params.append(service_category)
    if environment:
        res_clauses.append("environment = ?")
        res_params.append(environment)
    if business_unit:
        res_clauses.append("business_unit = ?")
        res_params.append(business_unit)

    res_sql = f"""
        SELECT COUNT(DISTINCT resource_id) AS distinct_attributed_resources
        FROM mart_resource_spend
        WHERE {' AND '.join(res_clauses)}
    """
    res_rows, res_ms = _fetch_dicts(res_sql, res_params, db_path=db_path)
    overview["dataset_scope"] = scope
    overview["distinct_attributed_resources"] = (
        res_rows[0]["distinct_attributed_resources"] if res_rows else 0
    )
    overview["query_time_ms"] = round(elapsed_ms + res_ms, 3)
    return overview


def query_by_provider(
    dataset: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    provider: Optional[str] = None,
    service_category: Optional[str] = None,
    environment: Optional[str] = None,
    business_unit: Optional[str] = None,
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Provider-wise expenditure breakdown."""
    scope = resolve_scope(dataset)
    where_sql, params = _build_where_clause(
        scope, date_from, date_to, provider, service_category, environment, business_unit
    )
    sql = f"""
        SELECT
            provider_name,
            SUM(line_item_count)::BIGINT AS line_items,
            COUNT(DISTINCT service_name) AS service_count,
            ROUND(SUM(billed_cost), 4) AS billed_cost,
            ROUND(SUM(effective_cost), 4) AS effective_cost,
            ROUND(SUM(list_cost), 4) AS list_cost
        FROM mart_cloud_spend
        WHERE {where_sql}
        GROUP BY 1
        ORDER BY billed_cost DESC
    """
    rows, elapsed_ms = _fetch_dicts(sql, params, db_path=db_path)
    return {"dataset_scope": scope, "query_time_ms": elapsed_ms, "rows": rows}


def query_by_service(
    dataset: Optional[str] = None,
    limit: int = 20,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    provider: Optional[str] = None,
    service_category: Optional[str] = None,
    environment: Optional[str] = None,
    business_unit: Optional[str] = None,
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Service-wise expenditure breakdown."""
    scope = resolve_scope(dataset)
    where_sql, params = _build_where_clause(
        scope, date_from, date_to, provider, service_category, environment, business_unit
    )
    params.append(limit)
    sql = f"""
        SELECT
            service_name,
            service_category,
            provider_name,
            SUM(line_item_count)::BIGINT AS line_items,
            ROUND(SUM(billed_cost), 4) AS billed_cost,
            ROUND(SUM(effective_cost), 4) AS effective_cost,
            ROUND(SUM(list_cost), 4) AS list_cost
        FROM mart_cloud_spend
        WHERE {where_sql}
        GROUP BY 1, 2, 3
        ORDER BY billed_cost DESC
        LIMIT ?
    """
    rows, elapsed_ms = _fetch_dicts(sql, params, db_path=db_path)
    return {"dataset_scope": scope, "query_time_ms": elapsed_ms, "rows": rows}


def query_by_resource(
    dataset: Optional[str] = None,
    limit: int = 20,
    include_unattributed: bool = False,
    provider: Optional[str] = None,
    service_category: Optional[str] = None,
    environment: Optional[str] = None,
    business_unit: Optional[str] = None,
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Top resource-wise expenditure breakdown supporting provider/env filters."""
    scope = resolve_scope(dataset)
    clauses = ["dataset_scope = ?"]
    params: List[Any] = [scope]
    if not include_unattributed:
        clauses.append("has_resource_id = TRUE")
    if provider:
        clauses.append("provider_name = ?")
        params.append(provider)
    if service_category:
        clauses.append("service_category = ?")
        params.append(service_category)
    if environment:
        clauses.append("environment = ?")
        params.append(environment)
    if business_unit:
        clauses.append("business_unit = ?")
        params.append(business_unit)
    params.append(limit)

    sql = f"""
        SELECT
            resource_id,
            resource_name,
            resource_type_display_name,
            provider_name,
            service_name,
            environment,
            business_unit,
            has_resource_id,
            line_item_count,
            ROUND(billed_cost, 4) AS billed_cost,
            ROUND(effective_cost, 4) AS effective_cost
        FROM mart_resource_spend
        WHERE {' AND '.join(clauses)}
        ORDER BY billed_cost DESC
        LIMIT ?
    """
    rows, elapsed_ms = _fetch_dicts(sql, params, db_path=db_path)
    return {"dataset_scope": scope, "query_time_ms": elapsed_ms, "rows": rows}


def query_daily_spend(
    dataset: Optional[str] = None,
    contiguous_only: bool = False,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    provider: Optional[str] = None,
    service_category: Optional[str] = None,
    environment: Optional[str] = None,
    business_unit: Optional[str] = None,
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Daily expenditure trend — uses filtered mart_cloud_spend whenever filters are active."""
    scope = resolve_scope(dataset)
    has_filters = any([date_from, date_to, provider, service_category, environment, business_unit])
    if not has_filters:
        extra = "AND is_contiguous_window = TRUE" if contiguous_only else ""
        sql = f"""
            SELECT
                charge_date::VARCHAR AS charge_date,
                billing_month::VARCHAR AS billing_month,
                line_item_count,
                distinct_resources,
                distinct_services,
                ROUND(total_billed_cost, 4) AS billed_cost,
                ROUND(total_effective_cost, 4) AS effective_cost,
                ROUND(gross_usage_billed_cost, 4) AS gross_usage_billed_cost,
                ROUND(purchase_and_tax_billed_cost, 4) AS purchase_and_tax_billed_cost,
                ROUND(credits_and_adjustments_billed_cost, 4) AS credits_and_adjustments_billed_cost,
                is_contiguous_window
            FROM int_daily_cost_summary
            WHERE dataset_scope = ? {extra}
            ORDER BY charge_date
        """
        rows, elapsed_ms = _fetch_dicts(sql, [scope], db_path=db_path)
        return {"dataset_scope": scope, "query_time_ms": elapsed_ms, "rows": rows}

    where_sql, params = _build_where_clause(
        scope, date_from, date_to, provider, service_category, environment, business_unit
    )
    sql = f"""
        SELECT
            charge_date::VARCHAR AS charge_date,
            billing_month::VARCHAR AS billing_month,
            SUM(line_item_count)::BIGINT AS line_item_count,
            SUM(distinct_resources)::BIGINT AS distinct_resources,
            COUNT(DISTINCT service_name) AS distinct_services,
            ROUND(SUM(billed_cost), 4) AS billed_cost,
            ROUND(SUM(effective_cost), 4) AS effective_cost,
            ROUND(SUM(CASE WHEN charge_category = 'Usage' AND billed_cost >= 0 THEN billed_cost ELSE 0.0 END), 4) AS gross_usage_billed_cost,
            ROUND(SUM(CASE WHEN charge_category IN ('Purchase', 'Tax', 'Other') AND billed_cost >= 0 THEN billed_cost ELSE 0.0 END), 4) AS purchase_and_tax_billed_cost,
            ROUND(SUM(CASE WHEN charge_category IN ('Credit', 'Adjustment') OR billed_cost < 0 THEN billed_cost ELSE 0.0 END), 4) AS credits_and_adjustments_billed_cost,
            TRUE AS is_contiguous_window
        FROM mart_cloud_spend
        WHERE {where_sql}
        GROUP BY 1, 2
        ORDER BY 1
    """
    rows, elapsed_ms = _fetch_dicts(sql, params, db_path=db_path)
    return {"dataset_scope": scope, "query_time_ms": elapsed_ms, "rows": rows}


def query_weekly_spend(
    dataset: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    provider: Optional[str] = None,
    service_category: Optional[str] = None,
    environment: Optional[str] = None,
    business_unit: Optional[str] = None,
    charge_category: Optional[str] = None,
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Weekly expenditure trend grouped by ISO week start date (Monday)."""
    scope = resolve_scope(dataset)
    where_sql, params = _build_where_clause(
        scope,
        date_from,
        date_to,
        provider,
        service_category,
        environment,
        business_unit,
        charge_category=charge_category,
    )
    sql = f"""
        SELECT
            DATE_TRUNC('week', charge_date)::DATE::VARCHAR AS billing_week,
            SUM(line_item_count)::BIGINT AS line_items,
            COUNT(DISTINCT charge_date) AS active_days,
            ROUND(SUM(billed_cost), 4) AS billed_cost,
            ROUND(SUM(effective_cost), 4) AS effective_cost,
            ROUND(SUM(list_cost), 4) AS list_cost
        FROM mart_cloud_spend
        WHERE {where_sql}
        GROUP BY 1
        ORDER BY 1
    """
    rows, elapsed_ms = _fetch_dicts(sql, params, db_path=db_path)
    return {"dataset_scope": scope, "query_time_ms": elapsed_ms, "rows": rows}


def query_monthly_spend(
    dataset: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    provider: Optional[str] = None,
    service_category: Optional[str] = None,
    environment: Optional[str] = None,
    business_unit: Optional[str] = None,
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Monthly expenditure trend."""
    scope = resolve_scope(dataset)
    where_sql, params = _build_where_clause(
        scope, date_from, date_to, provider, service_category, environment, business_unit
    )
    sql = f"""
        SELECT
            billing_month::VARCHAR AS billing_month,
            SUM(line_item_count)::BIGINT AS line_items,
            COUNT(DISTINCT charge_date) AS active_days,
            ROUND(SUM(billed_cost), 4) AS billed_cost,
            ROUND(SUM(effective_cost), 4) AS effective_cost,
            ROUND(SUM(list_cost), 4) AS list_cost
        FROM mart_cloud_spend
        WHERE {where_sql}
        GROUP BY 1
        ORDER BY 1
    """
    rows, elapsed_ms = _fetch_dicts(sql, params, db_path=db_path)
    return {"dataset_scope": scope, "query_time_ms": elapsed_ms, "rows": rows}


def query_by_region(
    dataset: Optional[str] = None,
    limit: int = 20,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    provider: Optional[str] = None,
    service_category: Optional[str] = None,
    environment: Optional[str] = None,
    business_unit: Optional[str] = None,
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Region-wise expenditure breakdown."""
    scope = resolve_scope(dataset)
    where_sql, params = _build_where_clause(
        scope, date_from, date_to, provider, service_category, environment, business_unit
    )
    params.append(limit)
    sql = f"""
        SELECT
            region_name,
            provider_name,
            SUM(line_item_count)::BIGINT AS line_items,
            ROUND(SUM(billed_cost), 4) AS billed_cost,
            ROUND(SUM(effective_cost), 4) AS effective_cost
        FROM mart_cloud_spend
        WHERE {where_sql}
        GROUP BY 1, 2
        ORDER BY billed_cost DESC
        LIMIT ?
    """
    rows, elapsed_ms = _fetch_dicts(sql, params, db_path=db_path)
    return {"dataset_scope": scope, "query_time_ms": elapsed_ms, "rows": rows}


def query_by_business_unit(
    dataset: Optional[str] = None,
    limit: int = 20,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    provider: Optional[str] = None,
    service_category: Optional[str] = None,
    environment: Optional[str] = None,
    business_unit: Optional[str] = None,
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Business-unit expenditure from tag_business_unit (explicitly reporting Untagged)."""
    scope = resolve_scope(dataset)
    where_sql, params = _build_where_clause(
        scope, date_from, date_to, provider, service_category, environment, business_unit
    )
    params.append(limit)
    sql = f"""
        SELECT
            business_unit,
            SUM(line_item_count)::BIGINT AS line_items,
            ROUND(SUM(billed_cost), 4) AS billed_cost,
            ROUND(SUM(effective_cost), 4) AS effective_cost
        FROM mart_cloud_spend
        WHERE {where_sql}
        GROUP BY 1
        ORDER BY billed_cost DESC
        LIMIT ?
    """
    rows, elapsed_ms = _fetch_dicts(sql, params, db_path=db_path)
    return {"dataset_scope": scope, "query_time_ms": elapsed_ms, "rows": rows}


def query_by_environment(
    dataset: Optional[str] = None,
    limit: int = 20,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    provider: Optional[str] = None,
    service_category: Optional[str] = None,
    environment: Optional[str] = None,
    business_unit: Optional[str] = None,
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Environment-wise expenditure from tag_environment (explicitly reporting Untagged)."""
    scope = resolve_scope(dataset)
    where_sql, params = _build_where_clause(
        scope, date_from, date_to, provider, service_category, environment, business_unit
    )
    params.append(limit)
    sql = f"""
        SELECT
            environment,
            SUM(line_item_count)::BIGINT AS line_items,
            ROUND(SUM(billed_cost), 4) AS billed_cost,
            ROUND(SUM(effective_cost), 4) AS effective_cost
        FROM mart_cloud_spend
        WHERE {where_sql}
        GROUP BY 1
        ORDER BY billed_cost DESC
        LIMIT ?
    """
    rows, elapsed_ms = _fetch_dicts(sql, params, db_path=db_path)
    return {"dataset_scope": scope, "query_time_ms": elapsed_ms, "rows": rows}


def query_by_charge_category(
    dataset: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    provider: Optional[str] = None,
    service_category: Optional[str] = None,
    environment: Optional[str] = None,
    business_unit: Optional[str] = None,
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Charge category breakdown (Usage, Credit, Adjustment, Tax, Purchase)."""
    scope = resolve_scope(dataset)
    where_sql, params = _build_where_clause(
        scope, date_from, date_to, provider, service_category, environment, business_unit
    )
    sql = f"""
        SELECT
            charge_category,
            SUM(line_item_count)::BIGINT AS line_items,
            ROUND(SUM(billed_cost), 4) AS billed_cost,
            ROUND(SUM(effective_cost), 4) AS effective_cost
        FROM mart_cloud_spend
        WHERE {where_sql}
        GROUP BY 1
        ORDER BY billed_cost DESC
    """
    rows, elapsed_ms = _fetch_dicts(sql, params, db_path=db_path)
    return {"dataset_scope": scope, "query_time_ms": elapsed_ms, "rows": rows}


def query_filter_options(
    dataset: Optional[str] = None,
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Return available filter values (providers, services, regions, environments, charge_categories, resources, dates)."""
    scope = resolve_scope(dataset)
    con = _connect(db_path)
    try:
        providers = [r[0] for r in con.execute("SELECT DISTINCT provider_name FROM mart_cloud_spend WHERE dataset_scope = ? ORDER BY 1", [scope]).fetchall()]
        services = [r[0] for r in con.execute("SELECT service_name FROM mart_cloud_spend WHERE dataset_scope = ? GROUP BY 1 ORDER BY SUM(billed_cost) DESC LIMIT 60", [scope]).fetchall()]
        regions = [r[0] for r in con.execute("SELECT region_name FROM mart_cloud_spend WHERE dataset_scope = ? GROUP BY 1 ORDER BY SUM(billed_cost) DESC LIMIT 60", [scope]).fetchall()]
        environments = [r[0] for r in con.execute("SELECT environment FROM mart_cloud_spend WHERE dataset_scope = ? GROUP BY 1 ORDER BY SUM(billed_cost) DESC", [scope]).fetchall()]
        charge_categories = [r[0] for r in con.execute("SELECT charge_category FROM mart_cloud_spend WHERE dataset_scope = ? GROUP BY 1 ORDER BY SUM(billed_cost) DESC", [scope]).fetchall()]
        resources = [r[0] for r in con.execute("SELECT resource_id FROM mart_resource_spend WHERE dataset_scope = ? AND has_resource_id = TRUE ORDER BY billed_cost DESC LIMIT 50", [scope]).fetchall()]
        date_bounds = con.execute("SELECT MIN(charge_date)::VARCHAR, MAX(charge_date)::VARCHAR FROM mart_cloud_spend WHERE dataset_scope = ?", [scope]).fetchone()
    finally:
        con.close()
    return {
        "dataset_scope": scope,
        "providers": providers,
        "services": services,
        "regions": regions,
        "environments": environments,
        "charge_categories": charge_categories,
        "resources": resources,
        "min_date": date_bounds[0] if date_bounds else None,
        "max_date": date_bounds[1] if date_bounds else None,
    }


def query_filtered_spend_summary(
    dataset: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    provider: Optional[str] = None,
    service_name: Optional[str] = None,
    region_name: Optional[str] = None,
    environment: Optional[str] = None,
    resource_id: Optional[str] = None,
    charge_category: Optional[str] = None,
    mvp_aws_azure_only: bool = False,
    db_path: Path = DUCKDB_PATH,
) -> Dict[str, Any]:
    """Flexible filtered spend aggregation supporting all Streamlit dashboard filters."""
    scope = resolve_scope(dataset)
    clauses = ["dataset_scope = ?"]
    params: List[Any] = [scope]
    if mvp_aws_azure_only:
        clauses.append("provider_name IN ('AWS', 'Microsoft')")
    if date_from:
        clauses.append("charge_date >= CAST(? AS DATE)")
        params.append(date_from)
    if date_to:
        clauses.append("charge_date <= CAST(? AS DATE)")
        params.append(date_to)
    if provider:
        clauses.append("provider_name = ?")
        params.append(provider)
    if service_name:
        clauses.append("service_name = ?")
        params.append(service_name)
    if region_name:
        clauses.append("region_name = ?")
        params.append(region_name)
    if environment:
        clauses.append("environment = ?")
        params.append(environment)
    if resource_id:
        clauses.append("resource_id = ?")
        params.append(resource_id)
    if charge_category:
        clauses.append("charge_category = ?")
        params.append(charge_category)

    where_sql = " AND ".join(clauses)
    con = _connect(db_path)
    try:
        ov_row = con.execute(
            f"""
            SELECT
                MIN(charge_date)::VARCHAR AS start_date,
                MAX(charge_date)::VARCHAR AS end_date,
                COUNT(DISTINCT charge_date) AS distinct_days,
                COUNT(*)::BIGINT AS total_line_items,
                COUNT(DISTINCT provider_name) AS provider_count,
                COUNT(DISTINCT service_name) AS service_count,
                COUNT(DISTINCT resource_id) FILTER (WHERE has_resource_id = TRUE) AS distinct_resources,
                ROUND(COALESCE(SUM(billed_cost), 0.0), 4) AS total_billed_cost,
                ROUND(COALESCE(SUM(effective_cost), 0.0), 4) AS total_effective_cost,
                ROUND(COALESCE(SUM(list_cost), 0.0), 4) AS total_list_cost,
                ROUND(COALESCE(SUM(CASE WHEN charge_category = 'Usage' AND billed_cost >= 0 THEN billed_cost ELSE 0.0 END), 0.0), 4) AS gross_usage_billed_cost,
                ROUND(COALESCE(SUM(CASE WHEN charge_category IN ('Purchase', 'Tax', 'Other') AND billed_cost >= 0 THEN billed_cost ELSE 0.0 END), 0.0), 4) AS purchase_and_tax_billed_cost,
                ROUND(COALESCE(SUM(CASE WHEN charge_category IN ('Credit', 'Adjustment') OR billed_cost < 0 THEN billed_cost ELSE 0.0 END), 0.0), 4) AS credits_and_adjustments_billed_cost
            FROM fact_cloud_cost
            WHERE {where_sql}
            """,
            params,
        ).fetchone()
        ov_cols = [
            "start_date",
            "end_date",
            "distinct_days",
            "total_line_items",
            "provider_count",
            "service_count",
            "distinct_resources",
            "total_billed_cost",
            "total_effective_cost",
            "total_list_cost",
            "gross_usage_billed_cost",
            "purchase_and_tax_billed_cost",
            "credits_and_adjustments_billed_cost",
        ]
        overview = dict(zip(ov_cols, ov_row))

        def _grp(sql_body: str) -> List[Dict[str, Any]]:
            rel = con.execute(sql_body, params)
            c = [d[0] for d in rel.description]
            return [dict(zip(c, r)) for r in rel.fetchall()]

        by_provider = _grp(f"SELECT provider_name, COUNT(*)::BIGINT AS line_items, ROUND(SUM(billed_cost), 4) AS billed_cost, ROUND(SUM(effective_cost), 4) AS effective_cost FROM fact_cloud_cost WHERE {where_sql} GROUP BY 1 ORDER BY billed_cost DESC")
        by_daily = _grp(f"SELECT charge_date::VARCHAR AS charge_date, COUNT(*)::BIGINT AS line_items, ROUND(SUM(billed_cost), 4) AS billed_cost, ROUND(SUM(effective_cost), 4) AS effective_cost FROM fact_cloud_cost WHERE {where_sql} GROUP BY 1 ORDER BY 1")
        by_weekly = _grp(f"SELECT DATE_TRUNC('week', charge_date)::DATE::VARCHAR AS billing_week, provider_name, COUNT(*)::BIGINT AS line_items, ROUND(SUM(billed_cost), 4) AS billed_cost, ROUND(SUM(effective_cost), 4) AS effective_cost FROM fact_cloud_cost WHERE {where_sql} GROUP BY 1, 2 ORDER BY 1, 4 DESC")
        by_monthly = _grp(f"SELECT billing_month::VARCHAR AS billing_month, provider_name, COUNT(*)::BIGINT AS line_items, ROUND(SUM(billed_cost), 4) AS billed_cost, ROUND(SUM(effective_cost), 4) AS effective_cost FROM fact_cloud_cost WHERE {where_sql} GROUP BY 1, 2 ORDER BY 1, 4 DESC")
        by_service = _grp(f"SELECT service_name, provider_name, service_category, COUNT(*)::BIGINT AS line_items, ROUND(SUM(billed_cost), 4) AS billed_cost, ROUND(SUM(effective_cost), 4) AS effective_cost FROM fact_cloud_cost WHERE {where_sql} GROUP BY 1, 2, 3 ORDER BY billed_cost DESC LIMIT 25")
        by_resource = _grp(f"SELECT resource_id, provider_name, service_name, has_resource_id, COUNT(*)::BIGINT AS line_items, ROUND(SUM(billed_cost), 4) AS billed_cost, ROUND(SUM(effective_cost), 4) AS effective_cost FROM fact_cloud_cost WHERE {where_sql} AND has_resource_id = TRUE GROUP BY 1, 2, 3, 4 ORDER BY billed_cost DESC LIMIT 25")
        by_region = _grp(f"SELECT region_name, provider_name, COUNT(*)::BIGINT AS line_items, ROUND(SUM(billed_cost), 4) AS billed_cost, ROUND(SUM(effective_cost), 4) AS effective_cost FROM fact_cloud_cost WHERE {where_sql} GROUP BY 1, 2 ORDER BY billed_cost DESC LIMIT 25")
        by_charge_category = _grp(f"SELECT charge_category, COUNT(*)::BIGINT AS line_items, ROUND(SUM(billed_cost), 4) AS billed_cost, ROUND(SUM(effective_cost), 4) AS effective_cost FROM fact_cloud_cost WHERE {where_sql} GROUP BY 1 ORDER BY billed_cost DESC")
    finally:
        con.close()

    return {
        "dataset_scope": scope,
        "overview": overview,
        "by_provider": by_provider,
        "daily": by_daily,
        "weekly": by_weekly,
        "monthly": by_monthly,
        "by_service": by_service,
        "by_resource": by_resource,
        "by_region": by_region,
        "by_charge_category": by_charge_category,
    }
