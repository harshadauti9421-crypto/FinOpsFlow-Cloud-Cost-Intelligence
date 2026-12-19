-- Staging view for Microsoft Azure records filtered from FOCUS 1.0 billing data.
SELECT *
FROM {{ ref('stg_focus_billing') }}
WHERE provider_name = 'Microsoft'
