-- Intermediate resource enrichment joining Microsoft ResourceTypes reference metadata where available.
SELECT
    u.*,
    COALESCE(rm.resource_display_name, u.resource_type) AS resource_type_display_name
FROM {{ ref('int_unified_cloud_cost') }} AS u
LEFT JOIN {{ ref('stg_resource_metadata') }} AS rm
    ON LOWER(TRIM(u.resource_type)) = rm.resource_type
