-- Ensure organization scopes remain strictly isolated and azure_ea_demo contains only Microsoft rows.
SELECT dataset_scope, provider_name, COUNT(*) AS row_count
FROM {{ ref('mart_cloud_spend') }}
WHERE (dataset_scope = 'microsoft_ea_demo_account' AND provider_name <> 'Microsoft')
   OR dataset_scope NOT IN ('focus_sandbox_multi_cloud_anonymized', 'microsoft_ea_demo_account')
GROUP BY 1, 2
