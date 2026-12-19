-- Intermediate cloud cost model covering AWS and Microsoft Azure MVP providers
-- across isolated organization dataset scopes.
SELECT *
FROM {{ ref('int_unified_cloud_cost') }}
WHERE provider_name IN ('AWS', 'Microsoft')
