-- Statistical anomaly results mart combining 7-day rolling baseline and Z-score flags.
-- Note: Isolation Forest multivariate scores are computed in Python (models/anomaly_detection/detector.py)
-- and persisted under data/analytics/.
WITH stats AS (
    SELECT
        *,
        AVG(total_billed_cost) OVER (PARTITION BY dataset_scope) AS scope_mean_cost,
        STDDEV_SAMP(total_billed_cost) OVER (PARTITION BY dataset_scope) AS scope_std_cost
    FROM {{ ref('mart_anomaly_features') }}
)
SELECT
    dataset_scope,
    charge_date,
    total_billed_cost AS actual_cost,
    COALESCE(rolling_7d_avg_billed_cost, historical_avg_billed_cost) AS expected_baseline,
    pct_change_vs_prev_day AS pct_change,
    CASE
        WHEN scope_std_cost > 1e-9 THEN (total_billed_cost - scope_mean_cost) / scope_std_cost
        ELSE 0.0
    END AS z_score,
    CASE
        WHEN scope_std_cost > 1e-9 AND ABS((total_billed_cost - scope_mean_cost) / scope_std_cost) >= 2.0 THEN TRUE
        ELSE FALSE
    END AS is_statistical_anomaly,
    'Statistical_ZScore_7dMA' AS detection_method
FROM stats
