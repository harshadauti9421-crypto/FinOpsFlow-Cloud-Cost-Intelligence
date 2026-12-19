-- Analytical mart providing historical daily features for Isolation Forest anomaly detection.
-- Rolling windows are computed strictly across contiguous daily observations.
WITH contiguous AS (
    SELECT *
    FROM {{ ref('int_daily_cost_summary') }}
    WHERE is_contiguous_window = TRUE
),
features AS (
    SELECT
        dataset_scope,
        charge_date,
        line_item_count,
        distinct_resources,
        distinct_services,
        total_billed_cost,
        total_effective_cost,
        gross_usage_billed_cost,
        credits_and_adjustments_billed_cost,
        LAG(total_billed_cost, 1) OVER (PARTITION BY dataset_scope ORDER BY charge_date) AS prev_day_billed_cost,
        AVG(total_billed_cost) OVER (
            PARTITION BY dataset_scope
            ORDER BY charge_date
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS rolling_7d_avg_billed_cost,
        AVG(total_billed_cost) OVER (PARTITION BY dataset_scope) AS historical_avg_billed_cost,
        EXTRACT('dow' FROM charge_date)::INTEGER AS day_of_week
    FROM contiguous
)
SELECT
    *,
    CASE
        WHEN prev_day_billed_cost IS NOT NULL AND ABS(prev_day_billed_cost) > 1e-9
            THEN ((total_billed_cost - prev_day_billed_cost) / ABS(prev_day_billed_cost)) * 100.0
        ELSE NULL
    END AS pct_change_vs_prev_day
FROM features
