-- Resource dimension with explicit handling of unattributed charges.
SELECT
    dataset_scope,
    COALESCE(resource_id, 'UNATTRIBUTED_NO_RESOURCE_ID') AS resource_id,
    MAX(resource_name) AS resource_name,
    MAX(resource_type_display_name) AS resource_type,
    MAX(provider_name) AS provider_name,
    MAX(service_name) AS primary_service,
    COALESCE(MAX(tag_environment), 'Untagged') AS environment,
    COALESCE(MAX(tag_business_unit), 'Untagged') AS business_unit,
    COALESCE(MAX(tag_cost_center), 'Untagged') AS cost_center,
    (resource_id IS NOT NULL) AS is_attributed
FROM {{ ref('int_resource_mapping') }}
GROUP BY 1, 2, 10
