-- Monthly cloud cost mart per dataset_scope, billing_month, and provider.
SELECT
    dataset_scope,
    billing_month,
    provider_name,
    billing_currency,
    SUM(line_item_count)::BIGINT AS line_item_count,
    COUNT(DISTINCT charge_date) AS active_days,
    ROUND(SUM(billed_cost), 6) AS total_billed_cost,
    ROUND(SUM(effective_cost), 6) AS total_effective_cost,
    ROUND(SUM(list_cost), 6) AS total_list_cost,
    ROUND(SUM(contracted_cost), 6) AS total_contracted_cost
FROM {{ ref('mart_cloud_spend') }}
GROUP BY 1, 2, 3, 4
