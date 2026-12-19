"""Chronological feature loaders reading DuckDB ML marts (no synthetic data)."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

import duckdb
import pandas as pd

from analytics.duckdb.queries import DUCKDB_PATH, resolve_scope


def load_anomaly_feature_frame(
    dataset: str, db_path: Path = DUCKDB_PATH
) -> pd.DataFrame:
    """Load contiguous daily anomaly features plus top service and resource contributors."""
    scope = resolve_scope(dataset)
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        daily_df = con.execute(
            """
            SELECT
                charge_date::VARCHAR AS charge_date,
                line_item_count,
                distinct_resources,
                distinct_services,
                total_billed_cost,
                total_effective_cost,
                gross_usage_billed_cost,
                credits_and_adjustments_billed_cost,
                prev_day_billed_cost,
                rolling_7d_avg_billed_cost,
                historical_avg_billed_cost,
                day_of_week,
                pct_change_vs_prev_day
            FROM mart_anomaly_features
            WHERE dataset_scope = ?
            ORDER BY charge_date
            """,
            [scope],
        ).df()

        top_svc_df = con.execute(
            """
            WITH svc_day AS (
                SELECT
                    charge_date::VARCHAR AS charge_date,
                    provider_name,
                    service_name,
                    service_category,
                    SUM(billed_cost) AS svc_billed_cost
                FROM mart_cloud_spend
                WHERE dataset_scope = ?
                GROUP BY 1, 2, 3, 4
            )
            SELECT
                charge_date,
                provider_name AS top_provider,
                service_name AS top_service,
                service_category AS top_service_category,
                ROUND(svc_billed_cost, 4) AS top_service_billed_cost
            FROM svc_day
            QUALIFY ROW_NUMBER() OVER (PARTITION BY charge_date ORDER BY ABS(svc_billed_cost) DESC) = 1
            """,
            [scope],
        ).df()

        top_res_df = con.execute(
            """
            WITH res_day AS (
                SELECT
                    charge_date::VARCHAR AS charge_date,
                    resource_id,
                    SUM(billed_cost) AS res_billed_cost
                FROM int_unified_cloud_cost
                WHERE dataset_scope = ?
                  AND resource_id IS NOT NULL
                GROUP BY 1, 2
            )
            SELECT
                charge_date,
                resource_id AS top_resource_id,
                ROUND(res_billed_cost, 4) AS top_resource_billed_cost
            FROM res_day
            QUALIFY ROW_NUMBER() OVER (PARTITION BY charge_date ORDER BY ABS(res_billed_cost) DESC) = 1
            """,
            [scope],
        ).df()
    finally:
        con.close()

    merged = daily_df.merge(top_svc_df, on="charge_date", how="left").merge(
        top_res_df, on="charge_date", how="left"
    )
    return merged


def load_forecasting_feature_frame(
    dataset: str, db_path: Path = DUCKDB_PATH
) -> pd.DataFrame:
    """Load contiguous chronological daily cost features for Linear Regression."""
    scope = resolve_scope(dataset)
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        df = con.execute(
            """
            SELECT
                charge_date::VARCHAR AS charge_date,
                day_index,
                day_of_week,
                billing_month_num,
                total_billed_cost,
                total_effective_cost,
                gross_usage_billed_cost,
                lag_1_billed_cost,
                lag_7_billed_cost,
                rolling_7d_avg_billed_cost,
                expanding_historical_avg_billed_cost
            FROM mart_cost_forecasting
            WHERE dataset_scope = ?
            ORDER BY charge_date
            """,
            [scope],
        ).df()
    finally:
        con.close()
    return df


def dataset_scope_slug(dataset: str) -> str:
    """Normalize dataset identifier for saved model filenames."""
    scope = resolve_scope(dataset)
    slug_map: Dict[str, str] = {
        "focus_sandbox_multi_cloud_anonymized": "focus_sample_100k",
        "microsoft_ea_demo_account": "azure_ea_demo",
    }
    return slug_map[scope]
