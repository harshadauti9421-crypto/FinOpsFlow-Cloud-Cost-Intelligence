-- Intermediate resource-level cost aggregation preserving unattributed rows explicitly.
SELECT
    dataset_scope,
    provider_name,
    service_name,
    COALESCE(resource_id, 'UNATTRIBUTED_NO_RESOURCE_ID') AS resource_id,
    (resource_id IS NOT NULL) AS has_resource_id,
    billing_currency,
    COUNT(*)::BIGINT AS line_item_count,
    ROUND(SUM(billed_cost), 6) AS billed_cost,
    ROUND(SUM(effective_cost), 6) AS effective_cost,
    ROUND(SUM(list_cost), 6) AS list_cost
FROM {{ ref('int_resource_mapping') }}
GROUP BY 1, 2, 3, 4, 5, 6
