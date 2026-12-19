-- Intermediate unified view across independent dataset scopes.
-- IMPORTANT: dataset_scope MUST always be preserved as a partition key;
-- different organizations (focus_sandbox vs microsoft_ea_demo) are NEVER combined into one total.
WITH unioned AS (
    SELECT * FROM {{ ref('stg_focus_billing') }}
    UNION ALL
    SELECT * FROM {{ ref('stg_cloud_billing') }}
)
SELECT
    dataset_scope || '::' || record_id AS row_surrogate_key,
    *
FROM unioned
