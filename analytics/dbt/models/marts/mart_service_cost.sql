-- Service-level cloud cost mart (canonical mart alias).
SELECT * FROM {{ ref('service_cost_analysis') }}
