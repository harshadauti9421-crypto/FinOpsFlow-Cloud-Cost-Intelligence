-- Intermediate daily cost summary per dataset_scope and charge_date.
-- Ensures gross_usage + purchase_and_tax + credits_and_adjustments == total_billed_cost exactly.
WITH daily_agg AS (
    SELECT
        dataset_scope,
        charge_date,
        DATE_TRUNC('month', charge_date)::DATE AS billing_month,
        COUNT(*) AS line_item_count,
        COUNT(DISTINCT resource_id) FILTER (WHERE resource_id IS NOT NULL) AS distinct_resources,
        COUNT(DISTINCT service_name) AS distinct_services,
        SUM(billed_cost) AS total_billed_cost,
        SUM(effective_cost) AS total_effective_cost,
        SUM(list_cost) AS total_list_cost,
        SUM(CASE WHEN charge_category = 'Usage' AND billed_cost >= 0 THEN billed_cost ELSE 0.0 END) AS gross_usage_billed_cost,
        SUM(CASE WHEN charge_category IN ('Purchase', 'Tax', 'Other') AND billed_cost >= 0 THEN billed_cost ELSE 0.0 END) AS purchase_and_tax_billed_cost,
        SUM(CASE WHEN charge_category IN ('Credit', 'Adjustment') OR billed_cost < 0 THEN billed_cost ELSE 0.0 END) AS credits_and_adjustments_billed_cost
    FROM {{ ref('int_unified_cloud_cost') }}
    GROUP BY 1, 2, 3
),
with_gaps AS (
    SELECT
        *,
        DATE_DIFF('day', LAG(charge_date) OVER (PARTITION BY dataset_scope ORDER BY charge_date), charge_date) AS days_since_prev,
        DATE_DIFF('day', charge_date, LEAD(charge_date) OVER (PARTITION BY dataset_scope ORDER BY charge_date)) AS days_to_next
    FROM daily_agg
)
SELECT
    dataset_scope,
    charge_date,
    billing_month,
    line_item_count,
    distinct_resources,
    distinct_services,
    ROUND(total_billed_cost, 6) AS total_billed_cost,
    ROUND(total_effective_cost, 6) AS total_effective_cost,
    ROUND(total_list_cost, 6) AS total_list_cost,
    ROUND(gross_usage_billed_cost, 6) AS gross_usage_billed_cost,
    ROUND(purchase_and_tax_billed_cost, 6) AS purchase_and_tax_billed_cost,
    ROUND(credits_and_adjustments_billed_cost, 6) AS credits_and_adjustments_billed_cost,
    CASE
        WHEN COALESCE(days_since_prev, 999) = 1 OR COALESCE(days_to_next, 999) = 1 THEN TRUE
        ELSE FALSE
    END AS is_contiguous_window
FROM with_gaps
