-- Cost allocation mart tracking business unit, team/cost center, environment,
-- resource ownership, and allocation method while reconciling 100% to mart_cloud_spend.
SELECT
    dataset_scope,
    billing_month,
    provider_name,
    COALESCE(tag_business_unit, 'Untagged') AS business_unit,
    COALESCE(tag_cost_center, 'Unassigned') AS team_cost_center,
    COALESCE(tag_environment, 'Untagged') AS environment,
    CASE
        WHEN resource_id IS NOT NULL THEN 'Owned (ResourceId Present)'
        ELSE 'Shared / Account-Level (No ResourceId)'
    END AS resource_ownership,
    CASE
        WHEN tag_business_unit IS NOT NULL OR tag_cost_center IS NOT NULL THEN 'Direct (Tagged Ownership)'
        WHEN resource_id IS NOT NULL THEN 'Usage-Attributed (ResourceId Only)'
        ELSE 'Equal / Unallocated Shared Pool'
    END AS allocation_method,
    COUNT(*)::BIGINT AS line_item_count,
    COUNT(DISTINCT resource_id) FILTER (WHERE resource_id IS NOT NULL)::BIGINT AS distinct_resources,
    ROUND(SUM(billed_cost), 6) AS billed_cost,
    ROUND(SUM(effective_cost), 6) AS effective_cost,
    ROUND(SUM(list_cost), 6) AS list_cost
FROM {{ ref('int_resource_mapping') }}
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
