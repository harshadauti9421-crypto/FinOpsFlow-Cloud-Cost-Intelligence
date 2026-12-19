-- Verify cost_allocation totals reconcile exactly with mart_cloud_spend per dataset_scope.
WITH alloc AS (
    SELECT dataset_scope, SUM(billed_cost) AS alloc_billed, SUM(effective_cost) AS alloc_effective
    FROM {{ ref('cost_allocation') }}
    GROUP BY 1
),
spend AS (
    SELECT dataset_scope, SUM(billed_cost) AS spend_billed, SUM(effective_cost) AS spend_effective
    FROM {{ ref('mart_cloud_spend') }}
    GROUP BY 1
)
SELECT
    a.dataset_scope,
    a.alloc_billed,
    s.spend_billed
FROM alloc a
JOIN spend s USING (dataset_scope)
WHERE ABS(a.alloc_billed - s.spend_billed) > 0.01
   OR ABS(a.alloc_effective - s.spend_effective) > 0.01
