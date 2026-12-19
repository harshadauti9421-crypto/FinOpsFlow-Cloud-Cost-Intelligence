-- Unified FOCUS 1.0 staging view across independent dataset scopes.
SELECT *
FROM {{ ref('int_unified_cloud_cost') }}
