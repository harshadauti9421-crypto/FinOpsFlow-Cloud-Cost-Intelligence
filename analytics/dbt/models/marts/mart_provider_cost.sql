-- Provider-level cloud cost mart separated by dataset_scope and billing_currency.
SELECT
    dataset_scope,
    provider_name,
    billing_currency,
    SUM(line_item_count)::BIGINT AS line_item_count,
    COUNT(DISTINCT service_name) AS service_count,
    COUNT(DISTINCT charge_date) AS active_days,
    ROUND(SUM(billed_cost), 6) AS total_billed_cost,
    ROUND(SUM(effective_cost), 6) AS total_effective_cost,
    ROUND(SUM(list_cost), 6) AS total_list_cost,
    ROUND(SUM(contracted_cost), 6) AS total_contracted_cost
FROM {{ ref('mart_cloud_spend') }}
GROUP BY 1, 2, 3
