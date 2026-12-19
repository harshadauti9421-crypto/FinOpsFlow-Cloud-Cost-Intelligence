-- Cloud Provider dimension table.
SELECT DISTINCT
    dataset_scope,
    provider_name,
    publisher_name,
    invoice_issuer_name
FROM {{ ref('int_unified_cloud_cost') }}
WHERE provider_name IS NOT NULL
