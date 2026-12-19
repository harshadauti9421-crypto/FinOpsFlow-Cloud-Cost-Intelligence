{{ config(materialized='table') }}
-- Staging table for clearly labelled demonstration user activity telemetry.
-- Note: is_demonstration_data is ALWAYS TRUE; never presented as real customer activity.
SELECT
    CAST(dataset_scope AS VARCHAR) AS dataset_scope,
    CAST(ActivityDate AS DATE) AS activity_date,
    LOWER(TRIM(CAST(UserType AS VARCHAR))) AS user_type,
    CAST(ActiveUsers AS BIGINT) AS active_users,
    CAST(TotalAPICalls AS BIGINT) AS total_api_calls,
    CAST(StorageUsageGB AS DOUBLE) AS storage_usage_gb,
    CAST(ComputeUsage AS DOUBLE) AS compute_usage,
    CAST(Environment AS VARCHAR) AS environment,
    CAST(Region AS VARCHAR) AS region,
    CAST(is_demonstration_data AS BOOLEAN) AS is_demonstration_data,
    CAST(data_classification AS VARCHAR) AS data_classification
FROM read_csv_auto('{{ var("telemetry_csv_path") }}', header=true)
