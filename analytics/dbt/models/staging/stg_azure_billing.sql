-- Staging view for Azure billing records (Microsoft EA Demo normalized to FOCUS 1.0).
SELECT *
FROM {{ ref('stg_cloud_billing') }}
