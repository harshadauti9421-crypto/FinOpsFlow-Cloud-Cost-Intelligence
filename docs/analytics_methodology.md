# FinOpsFlow — Cloud Cost Analytics Methodology

## 1. Scope Isolation & Financial Integrity

- Every SQL model and DuckDB query partitions by `dataset_scope` (`focus_sandbox_multi_cloud_anonymized` vs `microsoft_ea_demo_account`), preventing cross-organization mixing.
- All billing amounts are stored in their native source currency (`USD`); display conversions (`INR`, `EUR`, `GBP`, `JPY`) multiply at presentation time using `data/reference/currency_rates.csv`.
- Negative credits, refunds, and usage re-rating adjustments (`BilledCost < 0`) are preserved across all aggregations.

## 2. Expenditure Dimensions Implemented (`analytics/duckdb/queries.py`)

1. **Total & Overview Expenditure:** `get_overview_metrics` & `query_filtered_spend_summary`.
2. **Daily, Weekly & Monthly Trends:** `query_daily_spend`, `query_weekly_spend` (`DATE_TRUNC('week', charge_date)`), `query_monthly_spend` (`DATE_TRUNC('month', charge_date)`).
3. **Provider Comparison:** `query_by_provider` & `mart_provider_cost` (AWS vs Microsoft Azure, plus optional MVP filter excluding Oracle/Google Cloud).
4. **Service, Resource & Region Breakdown:** `query_by_service`, `query_by_resource` (strictly separating `has_resource_id = TRUE` from unattributed rows), `query_by_region`.
5. **Charge Category, Credits & Waterfall Bridge:** `query_by_charge_category` separates `Usage`, `Purchase`, `Credit`, `Adjustment`, and `Tax`. The Waterfall bridge reconciles:
   $$\text{Gross Usage} + \text{Purchases \& Tax} + \text{Credits \& Adjustments} = \text{Net Billed Cost}$$
6. **BilledCost vs EffectiveCost:** Both columns are preserved independently to distinguish invoiced cash outflows from amortized commitment costs.

## 3. Observed Baseline Totals (Measured from DuckDB)

- **`focus_sample_100k` (100,000 rows, 31 days):** Net BilledCost = `$1,426.9224`, EffectiveCost = `$914.6000`, ListCost = `$1,450.7245`. AWS = `$833.6123` (94,351 rows), Microsoft Azure = `$567.2104` (4,964 rows), Oracle = `$26.0832` (683 rows), Google Cloud = `$0.0165` (2 rows).
- **`azure_ea_demo` (135,272 rows, 19 days):** Net BilledCost = `$35,445.8590`, EffectiveCost = `$36,040.5961`, ListCost = `$35,426.9595`.
