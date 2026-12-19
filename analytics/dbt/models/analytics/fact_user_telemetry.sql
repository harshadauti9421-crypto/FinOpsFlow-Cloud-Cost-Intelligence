-- Fact table of clearly labelled demonstration user activity telemetry.
-- Note: is_demonstration_data is TRUE for all rows.
SELECT
    dataset_scope || '::' || CAST(activity_date AS VARCHAR) || '::' || environment || '::' || region || '::' || user_type AS telemetry_key,
    dataset_scope,
    activity_date,
    user_type,
    active_users,
    total_api_calls,
    storage_usage_gb,
    compute_usage,
    environment,
    region,
    is_demonstration_data,
    data_classification
FROM {{ ref('stg_user_telemetry') }}
