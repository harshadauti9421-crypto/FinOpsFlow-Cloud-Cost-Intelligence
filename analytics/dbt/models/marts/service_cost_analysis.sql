-- Service-level cloud cost analysis mart.
SELECT
    dataset_scope,
    provider_name,
    service_category,
    service_name,
    billing_currency,
    SUM(line_item_count)::BIGINT AS line_item_count,
    COUNT(DISTINCT charge_date) AS active_days,
    ROUND(SUM(billed_cost), 6) AS total_billed_cost,
    ROUND(SUM(effective_cost), 6) AS total_effective_cost,
    ROUND(SUM(list_cost), 6) AS total_list_cost,
    ROUND(AVG(billed_cost), 6) AS avg_row_billed_cost
FROM {{ ref('mart_cloud_spend') }}
GROUP BY 1, 2, 3, 4, 5
