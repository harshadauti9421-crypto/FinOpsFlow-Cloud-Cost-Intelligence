-- Daily unit economics mart joining daily_cloud_cost with clearly labelled
-- demonstration user activity telemetry at 1:1 (dataset_scope, charge_date) grain.
WITH daily_tel AS (
    SELECT
        dataset_scope,
        activity_date,
        SUM(CASE WHEN user_type = 'premium' THEN active_users ELSE 0 END) AS premium_active_users,
        SUM(CASE WHEN user_type = 'free' THEN active_users ELSE 0 END) AS free_active_users,
        SUM(active_users) AS total_active_users,
        SUM(CASE WHEN user_type = 'premium' THEN total_api_calls ELSE 0 END) AS premium_api_calls,
        SUM(CASE WHEN user_type = 'free' THEN total_api_calls ELSE 0 END) AS free_api_calls,
        SUM(total_api_calls) AS total_api_calls,
        SUM(storage_usage_gb) AS total_storage_gb,
        SUM(compute_usage) AS total_compute_usage,
        BOOL_AND(is_demonstration_data) AS telemetry_is_demonstration
    FROM {{ ref('fact_user_telemetry') }}
    GROUP BY 1, 2
)
SELECT
    d.dataset_scope,
    d.charge_date,
    d.billing_month,
    d.total_billed_cost,
    d.total_effective_cost,
    d.gross_usage_billed_cost,
    t.premium_active_users,
    t.free_active_users,
    t.total_active_users,
    t.premium_api_calls,
    t.free_api_calls,
    t.total_api_calls,
    t.total_storage_gb,
    t.total_compute_usage,
    COALESCE(t.telemetry_is_demonstration, FALSE) AS telemetry_is_demonstration,
    CASE
        WHEN t.total_api_calls > 0 THEN
            ROUND(d.total_billed_cost * (CAST(t.premium_api_calls AS DOUBLE) / CAST(t.total_api_calls AS DOUBLE)), 6)
        ELSE NULL
    END AS allocated_premium_billed_cost,
    CASE
        WHEN t.total_api_calls > 0 THEN
            ROUND(d.total_billed_cost * (CAST(t.free_api_calls AS DOUBLE) / CAST(t.total_api_calls AS DOUBLE)), 6)
        ELSE NULL
    END AS allocated_free_billed_cost,
    CASE
        WHEN t.total_api_calls > 0 AND t.premium_active_users > 0 THEN
            ROUND(
                (d.total_billed_cost * (CAST(t.premium_api_calls AS DOUBLE) / CAST(t.total_api_calls AS DOUBLE)))
                / CAST(t.premium_active_users AS DOUBLE),
                6
            )
        ELSE NULL
    END AS cost_per_premium_user,
    CASE
        WHEN t.total_active_users > 0 THEN
            ROUND(d.total_billed_cost / CAST(t.total_active_users AS DOUBLE), 6)
        ELSE NULL
    END AS cost_per_active_user,
    CASE
        WHEN t.total_api_calls > 0 THEN
            ROUND(d.total_billed_cost / CAST(t.total_api_calls AS DOUBLE), 8)
        ELSE NULL
    END AS cost_per_api_call,
    CASE
        WHEN t.total_api_calls > 0 THEN 'Usage-Based (Premium API Call Share) [Demo Telemetry]'
        ELSE 'Unavailable (No Matching Telemetry)'
    END AS allocation_methodology
FROM {{ ref('daily_cloud_cost') }} d
LEFT JOIN daily_tel t
    ON d.dataset_scope = t.dataset_scope
   AND d.charge_date = t.activity_date
