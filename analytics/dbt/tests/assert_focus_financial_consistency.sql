-- Financial consistency check: mart_cloud_spend totals must equal staging totals per dataset_scope.
WITH stg_totals AS (
    SELECT dataset_scope, SUM(billed_cost) AS stg_billed, SUM(effective_cost) AS stg_effective
    FROM {{ ref('int_unified_cloud_cost') }}
    GROUP BY 1
),
mart_totals AS (
    SELECT dataset_scope, SUM(billed_cost) AS mart_billed, SUM(effective_cost) AS mart_effective
    FROM {{ ref('mart_cloud_spend') }}
    GROUP BY 1
)
SELECT
    s.dataset_scope,
    s.stg_billed,
    m.mart_billed,
    s.stg_effective,
    m.mart_effective
FROM stg_totals s
JOIN mart_totals m USING (dataset_scope)
WHERE ABS(s.stg_billed - m.mart_billed) > 0.001
   OR ABS(s.stg_effective - m.mart_effective) > 0.001
