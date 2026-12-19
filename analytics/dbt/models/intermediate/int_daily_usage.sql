-- Intermediate daily usage summary grouped strictly by matching ConsumedUnit.
SELECT
    dataset_scope,
    charge_date,
    provider_name,
    COALESCE(consumed_unit, 'Unspecified') AS consumed_unit,
    COUNT(*)::BIGINT AS line_item_count,
    ROUND(SUM(CASE WHEN consumed_quantity > 0 THEN consumed_quantity ELSE 0.0 END), 6) AS total_positive_quantity,
    ROUND(SUM(billed_cost), 6) AS billed_cost,
    ROUND(SUM(effective_cost), 6) AS effective_cost
FROM {{ ref('int_unified_cloud_cost') }}
GROUP BY 1, 2, 3, 4
