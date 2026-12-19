-- Daily cloud cost mart (canonical mart alias).
SELECT * FROM {{ ref('daily_cloud_cost') }}
