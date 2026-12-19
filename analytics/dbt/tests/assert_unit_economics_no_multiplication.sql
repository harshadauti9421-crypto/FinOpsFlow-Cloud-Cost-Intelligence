-- Verify joining telemetry in unit_economics never multiplies daily cloud costs.
WITH ue_totals AS (
    SELECT dataset_scope, COUNT(*) AS ue_days, SUM(total_billed_cost) AS ue_billed
    FROM {{ ref('unit_economics') }}
    GROUP BY 1
),
daily_totals AS (
    SELECT dataset_scope, COUNT(*) AS d_days, SUM(total_billed_cost) AS d_billed
    FROM {{ ref('daily_cloud_cost') }}
    GROUP BY 1
)
SELECT
    u.dataset_scope,
    u.ue_days,
    d.d_days,
    u.ue_billed,
    d.d_billed
FROM ue_totals u
JOIN daily_totals d USING (dataset_scope)
WHERE u.ue_days <> d.d_days
   OR ABS(u.ue_billed - d.d_billed) > 0.01
