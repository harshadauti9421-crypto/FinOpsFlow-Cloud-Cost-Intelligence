-- Analytical mart providing chronological lag features for Linear Regression cost forecasting.
WITH contiguous AS (
    SELECT *
    FROM {{ ref('int_daily_cost_summary') }}
    WHERE is_contiguous_window = TRUE
)
SELECT
    dataset_scope,
    charge_date,
    ROW_NUMBER() OVER (PARTITION BY dataset_scope ORDER BY charge_date) - 1 AS day_index,
    EXTRACT('dow' FROM charge_date)::INTEGER AS day_of_week,
    EXTRACT('month' FROM charge_date)::INTEGER AS billing_month_num,
    total_billed_cost,
    total_effective_cost,
    gross_usage_billed_cost,
    LAG(total_billed_cost, 1) OVER (PARTITION BY dataset_scope ORDER BY charge_date) AS lag_1_billed_cost,
    LAG(total_billed_cost, 7) OVER (PARTITION BY dataset_scope ORDER BY charge_date) AS lag_7_billed_cost,
    AVG(total_billed_cost) OVER (
        PARTITION BY dataset_scope
        ORDER BY charge_date
        ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
    ) AS rolling_7d_avg_billed_cost,
    AVG(total_billed_cost) OVER (
        PARTITION BY dataset_scope
        ORDER BY charge_date
        ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
    ) AS expanding_historical_avg_billed_cost
FROM contiguous
