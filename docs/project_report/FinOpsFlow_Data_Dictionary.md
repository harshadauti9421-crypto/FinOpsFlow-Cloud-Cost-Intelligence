# FinOpsFlow — Comprehensive Data Dictionary

## 1. Normalized FOCUS 1.0 Core Schema (`data/normalized/*.parquet` & `fact_cloud_cost`)

| Column (FOCUS / Fact) | DuckDB Type | Nullable | Source Origin | Business Meaning |
|---|---|---|---|---|
| `row_surrogate_key` | VARCHAR | No | Derived (`dataset_scope \|\| '::' \|\| record_id`) | Globally unique surrogate key across isolated scopes |
| `dataset_scope` | VARCHAR | No | Pipeline lineage | Organization partition (`focus_sandbox_multi_cloud_anonymized` or `microsoft_ea_demo_account`) |
| `record_id` (`Id`) | VARCHAR | No | FOCUS `Id` or generated `az-ea-{n}` | Line-item identifier |
| `provider_name` (`ProviderName`) | VARCHAR | No | FOCUS / Constant `Microsoft` | Cloud provider (`AWS`, `Microsoft`, `Oracle`, `Google Cloud`) |
| `publisher_name` (`PublisherName`) | VARCHAR | Yes | FOCUS / `Services.csv` | Service publisher |
| `invoice_issuer_name` | VARCHAR | Yes | FOCUS / `Microsoft` | Billing invoice issuer |
| `billing_account_id` | VARCHAR | No | FOCUS / Azure `BillingAccountId` | Billing account identifier |
| `billing_currency` | VARCHAR | No | FOCUS / `COALESCE(..., 'MISSING')` | ISO 4217 currency code (`USD`, or `MISSING` on 4 FOCUS rows) |
| `billing_period_start` / `end` | TIMESTAMP | No | FOCUS / Azure EA | Billing invoice period boundaries |
| `charge_period_start` / `end` | TIMESTAMP | No | FOCUS / Azure `Date` to `[d, d+1d)` | Usage charge time window |
| `charge_date` | DATE | No | `CAST(ChargePeriodStart AS DATE)` | Daily calendar date for aggregation |
| `billing_month` | DATE | No | `DATE_TRUNC('month', charge_date)` | First day of billing month |
| `charge_category` | VARCHAR | No | FOCUS / Azure `AZURE_CHARGE_CATEGORY_MAP` | `Usage`, `Purchase`, `Credit`, `Adjustment`, `Tax`, `Other` |
| `pricing_category` | VARCHAR | Yes | FOCUS / Azure `AZURE_PRICING_CATEGORY_MAP` | `Standard`, `Committed`, `Dynamic`, `Other`, `Unspecified` |
| `service_category` | VARCHAR | Yes | FOCUS / `Services.csv` | Service family (`Compute`, `Storage`, `Databases`, `Analytics`, etc.) |
| `service_name` | VARCHAR | No | FOCUS / `Services.csv` fallback `MeterCategory` | Cloud service name |
| `region_id` / `region_name` | VARCHAR | Yes | FOCUS / `Regions.csv` | Standardized region code and human-readable name |
| `resource_id` | VARCHAR | No (Fact) | FOCUS / Azure `ResourceId` (`UNATTRIBUTED_NO_RESOURCE_ID` if null) | Cloud resource identifier |
| `has_resource_id` | BOOLEAN | No | `(resource_id IS NOT NULL)` | True when genuine resource attribution exists |
| `billed_cost` | DOUBLE | No | FOCUS `BilledCost` / EA `Actual.CostInBillingCurrency` | Invoiced expenditure (negatives preserved) |
| `effective_cost` | DOUBLE | No | FOCUS `EffectiveCost` / EA `Amortized.CostInBillingCurrency` | Amortized cost including reservation/savings plan usage |
| `list_cost` | DOUBLE | Yes | FOCUS `ListCost` / `PayGPrice * Quantity` | On-demand public list equivalent cost |
| `contracted_cost` | DOUBLE | Yes | FOCUS `ContractedCost` / `UnitPrice * Quantity` | Contracted EA/enterprise rate cost |
| `consumed_quantity` | DOUBLE | Yes | FOCUS `ConsumedQuantity` / `Quantity * PricingBlockSize` | Metered consumption volume |
| `consumed_unit` | VARCHAR | Yes | FOCUS `ConsumedUnit` / `PricingUnits.DistinctUnits` | Standardized unit (`Hours`, `GB-Months`, `Requests`, `vCPU-Hours`) |
| `environment` (`tag_environment`) | VARCHAR | No | Parsed JSON `Tags['environment']` / `'env'` | Environment (`prod`, `dev`, `Untagged`) |
| `business_unit` (`tag_business_unit`) | VARCHAR | No | Parsed JSON `Tags['business_unit']` / `'org'` | Business unit (`Untagged` when absent) |
| `cost_center` (`tag_cost_center`) | VARCHAR | No | JSON `CostCenter` / `x_CostCenter` | Cost center identifier |

## 2. Cleaning & Data Quality Audit Columns (`data/processed/*.parquet`)

| Column | Type | Meaning |
|---|---|---|
| `dq_has_resource_id` | Boolean | `True` when `ResourceId` is non-null, non-empty, and not `"null"` |
| `dq_is_cost_iqr_outlier` | Boolean | `True` when line-item cost falls outside `[Q1 - 1.5*IQR, Q3 + 1.5*IQR]` (flagged only) |
| `dq_cleaning_status` | String | `'clean'` or `'flagged_invalid'` (unparseable date, non-numeric cost/usage, or missing currency) |
| `dq_cleaning_reason` | String | Semicolon-delimited audit reason (`UNPARSEABLE_DATE`, `NON_NUMERIC_COST_OR_USAGE`, `MISSING_CURRENCY`) |
| `dq_charge_category_normalized` | Boolean | `True` when lowercase `'usage'` was normalized to `'Usage'` |
| `dq_has_missing_currency` | Boolean | `True` when `BillingCurrency` is null |
| `dq_has_negative_billed_cost` | Boolean | `True` when `BilledCost < 0` (credit/refund/adjustment preserved) |

## 3. Demonstration Telemetry & Deployment Tables (`data/telemetry/`)

> **Disclosure:** Clearly labelled synthetic demonstration data (`is_demonstration_data = True`).

| File | Column | Type | Description |
|---|---|---|---|
| `demo_user_activity_telemetry.csv` | `dataset_scope`, `ActivityDate`, `UserType`, `ActiveUsers`, `TotalAPICalls`, `StorageUsageGB`, `ComputeUsage`, `Environment`, `Region`, `is_demonstration_data`, `data_classification` | CSV | Daily user counts (`premium` / `free`) and API call volumes aligned to Sept 2024 (`focus_sandbox`) and June 2024 (`microsoft_ea_demo`) |
| `demo_deployment_events.csv` | `deployment_id`, `dataset_scope`, `DeploymentDate`, `ServiceName`, `Environment`, `ReleaseVersion`, `Description`, `is_demonstration_data`, `data_classification` | CSV | 3 simulated deployment events (`2024-09-15`, `2024-09-22`, `2024-06-10`) |

## 4. Analytical Marts (`analytics/dbt/models/marts/`)

| Model | Grain | Key Output Columns |
|---|---|---|
| `daily_cloud_cost` / `mart_daily_cloud_cost` | `(dataset_scope, charge_date)` | `total_billed_cost`, `total_effective_cost`, `gross_usage_billed_cost`, `purchase_and_tax_billed_cost`, `credits_and_adjustments_billed_cost`, `is_contiguous_window` |
| `monthly_cloud_cost` / `mart_monthly_cloud_cost` | `(dataset_scope, billing_month, provider_name, billing_currency)` | `line_item_count`, `active_days`, `total_billed_cost`, `total_effective_cost`, `total_list_cost` |
| `mart_provider_cost` | `(dataset_scope, provider_name, billing_currency)` | `line_item_count`, `service_count`, `active_days`, `total_billed_cost`, `total_effective_cost` |
| `service_cost_analysis` / `mart_service_cost` | `(dataset_scope, provider_name, service_category, service_name, billing_currency)` | `total_billed_cost`, `total_effective_cost`, `avg_row_billed_cost` |
| `mart_resource_spend` / `mart_resource_cost` | `(dataset_scope, provider_name, service_name, service_category, resource_id, environment)` | `has_resource_id`, `billed_cost`, `effective_cost`, `list_cost` |
| `cost_allocation` | `(dataset_scope, billing_month, provider_name, business_unit, team_cost_center, environment, resource_ownership, allocation_method)` | `line_item_count`, `distinct_resources`, `billed_cost`, `effective_cost`, `list_cost` |
| `unit_economics` | `(dataset_scope, charge_date)` | `cost_per_premium_user`, `cost_per_active_user`, `cost_per_api_call`, `allocated_premium_billed_cost`, `allocated_free_billed_cost`, `telemetry_is_demonstration` |
| `mart_anomaly_features` & `mart_anomaly_results` | `(dataset_scope, charge_date)` (contiguous) | `rolling_7d_avg_billed_cost`, `pct_change_vs_prev_day`, `z_score`, `is_statistical_anomaly`, `detection_method` |
| `mart_cost_forecasting` | `(dataset_scope, charge_date)` (contiguous) | `day_index`, `day_of_week`, `lag_1_billed_cost`, `lag_7_billed_cost`, `rolling_7d_avg_billed_cost` |
