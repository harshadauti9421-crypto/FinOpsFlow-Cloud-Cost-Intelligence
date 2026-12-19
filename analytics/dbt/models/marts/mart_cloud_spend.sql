-- Analytical mart supporting multi-dimensional cloud spend exploration.
SELECT
    dataset_scope,
    billing_month,
    charge_date,
    provider_name,
    COALESCE(service_category, 'Unclassified') AS service_category,
    service_name,
    COALESCE(region_name, region_id, 'Unspecified') AS region_name,
    charge_category,
    COALESCE(pricing_category, 'Unspecified') AS pricing_category,
    billing_currency,
    COALESCE(tag_environment, 'Untagged') AS environment,
    COALESCE(tag_business_unit, 'Untagged') AS business_unit,
    COALESCE(tag_application, 'Untagged') AS application,
    COALESCE(tag_cost_center, 'Untagged') AS cost_center,
    COUNT(*) AS line_item_count,
    COUNT(DISTINCT resource_id) FILTER (WHERE resource_id IS NOT NULL) AS distinct_resources,
    SUM(billed_cost) AS billed_cost,
    SUM(effective_cost) AS effective_cost,
    SUM(list_cost) AS list_cost,
    SUM(contracted_cost) AS contracted_cost
FROM {{ ref('int_resource_mapping') }}
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14
