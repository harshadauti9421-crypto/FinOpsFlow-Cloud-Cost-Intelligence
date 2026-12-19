-- Analytical mart for resource-level expenditure (explicitly labeling unattributed rows).
SELECT
    dataset_scope,
    provider_name,
    service_name,
    COALESCE(service_category, 'Unclassified') AS service_category,
    COALESCE(resource_id, 'UNATTRIBUTED_NO_RESOURCE_ID') AS resource_id,
    MAX(resource_name) AS resource_name,
    MAX(resource_type_display_name) AS resource_type_display_name,
    COALESCE(MAX(tag_environment), 'Untagged') AS environment,
    COALESCE(MAX(tag_business_unit), 'Untagged') AS business_unit,
    (resource_id IS NOT NULL) AS has_resource_id,
    COUNT(*) AS line_item_count,
    SUM(billed_cost) AS billed_cost,
    SUM(effective_cost) AS effective_cost,
    SUM(list_cost) AS list_cost
FROM {{ ref('int_resource_mapping') }}
GROUP BY 1, 2, 3, 4, 5, 10
