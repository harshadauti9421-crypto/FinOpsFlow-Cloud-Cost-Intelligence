-- Calendar Date dimension derived from observed billing charge dates.
SELECT DISTINCT
    charge_date AS date_key,
    EXTRACT('year' FROM charge_date)::INT AS year,
    EXTRACT('month' FROM charge_date)::INT AS month,
    EXTRACT('day' FROM charge_date)::INT AS day,
    EXTRACT('dow' FROM charge_date)::INT AS day_of_week,
    STRFTIME(charge_date, '%Y-%m') AS year_month,
    (EXTRACT('dow' FROM charge_date) IN (0, 6)) AS is_weekend
FROM {{ ref('int_unified_cloud_cost') }}
WHERE charge_date IS NOT NULL
