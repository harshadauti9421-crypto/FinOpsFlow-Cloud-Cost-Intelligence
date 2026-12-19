-- Analytical mart grouping cost and actual consumed quantities strictly by matching unit.
SELECT
    dataset_scope,
    charge_date,
    provider_name,
    COALESCE(service_category, 'Unclassified') AS service_category,
    service_name,
    consumed_unit,
    COUNT(*) AS line_item_count,
    COUNT(DISTINCT resource_id) FILTER (WHERE resource_id IS NOT NULL) AS distinct_resources,
    SUM(billed_cost) AS billed_cost,
    SUM(effective_cost) AS effective_cost,
    SUM(consumed_quantity) AS consumed_quantity,
    CASE
        WHEN SUM(consumed_quantity) > 0 THEN SUM(billed_cost) / SUM(consumed_quantity)
        ELSE NULL
    END AS billed_cost_per_consumed_unit,
    CASE
        WHEN SUM(consumed_quantity) > 0 THEN SUM(effective_cost) / SUM(consumed_quantity)
        ELSE NULL
    END AS effective_cost_per_consumed_unit
FROM {{ ref('int_unified_cloud_cost') }}
WHERE consumed_unit IS NOT NULL
  AND consumed_quantity IS NOT NULL
GROUP BY 1, 2, 3, 4, 5, 6
