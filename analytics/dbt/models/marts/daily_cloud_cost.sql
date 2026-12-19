-- Daily cloud cost mart per dataset_scope and charge_date.
SELECT
    dataset_scope,
    charge_date,
    billing_month,
    line_item_count,
    distinct_resources,
    distinct_services,
    total_billed_cost,
    total_effective_cost,
    total_list_cost,
    gross_usage_billed_cost,
    purchase_and_tax_billed_cost,
    credits_and_adjustments_billed_cost,
    is_contiguous_window
FROM {{ ref('int_daily_cost_summary') }}
