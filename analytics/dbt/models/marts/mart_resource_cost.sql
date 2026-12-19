-- Resource-level cloud cost mart (canonical mart alias).
SELECT * FROM {{ ref('mart_resource_spend') }}
