-- Monthly cloud cost mart (canonical mart alias).
SELECT * FROM {{ ref('monthly_cloud_cost') }}
