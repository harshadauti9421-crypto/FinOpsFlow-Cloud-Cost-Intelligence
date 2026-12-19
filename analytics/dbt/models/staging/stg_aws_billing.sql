-- Staging view for AWS billing records extracted from the FOCUS 1.0 anonymized sample.
SELECT *
FROM {{ ref('stg_focus_billing') }}
WHERE provider_name = 'AWS'
