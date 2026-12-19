# FinOpsFlow — Data Dictionary

## 1. Core FOCUS 1.0 Standardized Billing Columns (`fact_cloud_cost` / Normalized Parquet)

| Column Name | Data Type | Nullable | Description |
|---|---|---|---|
| `row_surrogate_key` | VARCHAR | No | Surrogate key (`dataset_scope \|\| '::' \|\| record_id`) |
| `dataset_scope` | VARCHAR | No | Organization partition (`focus_sandbox_multi_cloud_anonymized` or `microsoft_ea_demo_account`) |
| `record_id` | VARCHAR | No | Source billing line-item identifier (`Id`) |
| `provider_name` | VARCHAR | No | Cloud provider (`AWS`, `Microsoft`, `Oracle`, `Google Cloud`) |
| `publisher_name` | VARCHAR | Yes | Service publisher name |
| `invoice_issuer_name` | VARCHAR | Yes | Billing invoice issuer |
| `billing_account_id` | VARCHAR | No | Billing account identifier |
| `billing_currency` | VARCHAR | No | ISO 4217 billing currency code (or `'MISSING'` when null in upstream source) |
| `billing_period_start` | TIMESTAMP | No | Inclusive billing period start timestamp |
| `billing_period_end` | TIMESTAMP | No | Exclusive billing period end timestamp |
| `charge_period_start` | TIMESTAMP | No | Inclusive charge period start timestamp |
| `charge_period_end` | TIMESTAMP | No | Exclusive charge period end timestamp |
| `charge_date` | DATE | No | Daily charge date derived from `ChargePeriodStart` |
| `billing_month` | DATE | No | First day of billing month derived from `charge_date` |
| `charge_category` | VARCHAR | No | Canonical FOCUS charge category (`Usage`, `Purchase`, `Credit`, `Adjustment`, `Tax`, `Other`) |
| `pricing_category` | VARCHAR | Yes | FOCUS pricing category (`Standard`, `Committed`, `Dynamic`, `Other`, `Unspecified`) |
| `service_category` | VARCHAR | Yes | High-level FOCUS service category (`Compute`, `Storage`, `Databases`, etc.) |
| `service_name` | VARCHAR | No | Cloud service name (`Amazon Elastic Compute Cloud`, `Virtual Machines`, etc.) |
| `region_id` / `region_name` | VARCHAR | Yes | Standardized cloud region ID and display name |
| `resource_id` | VARCHAR | No (fact) | Resource identifier (`UNATTRIBUTED_NO_RESOURCE_ID` in `fact_cloud_cost` when null upstream) |
| `has_resource_id` | BOOLEAN | No | `TRUE` when genuine `ResourceId` is present; prevents attributing account fees to resources |
| `billed_cost` | DOUBLE | No | Invoiced / billed cost in billing currency (negative values preserved for credits/adjustments) |
| `effective_cost` | DOUBLE | No | Amortized effective cost including commitment discounts |
| `list_cost` | DOUBLE | Yes | Public list / on-demand equivalent cost |
| `contracted_cost` | DOUBLE | Yes | Contracted rate cost |
| `consumed_quantity` | DOUBLE | Yes | Usage volume in `consumed_unit` |
| `consumed_unit` | VARCHAR | Yes | Usage unit (`Hours`, `GB-Months`, `Requests`, `vCPU-Hours`, etc.) |
| `environment` | VARCHAR | No | Extracted from JSON `Tags` (`environment`/`env`); `'Untagged'` when absent |
| `business_unit` | VARCHAR | No | Extracted from JSON `Tags` (`business_unit`/`org`); `'Untagged'` when absent |
| `cost_center` | VARCHAR | No | Extracted from JSON `Tags` (`CostCenter` or `x_CostCenter`); `'Untagged'` when absent |

## 2. Demonstration Telemetry & Deployment Tables (`data/telemetry/`)

> **Disclosure:** Clearly labelled synthetic demonstration data (`is_demonstration_data = TRUE`).

| Table / File | Key Fields | Description |
|---|---|---|
| `demo_user_activity_telemetry.csv` (`stg_user_telemetry`) | `dataset_scope`, `ActivityDate`, `UserType` (`premium`/`free`), `ActiveUsers`, `TotalAPICalls`, `StorageUsageGB`, `ComputeUsage`, `Environment`, `Region`, `is_demonstration_data` | Daily user and API volume aligned to billing calendar dates for unit economics demonstration |
| `demo_deployment_events.csv` (`stg_deployment_events`) | `deployment_id`, `dataset_scope`, `DeploymentDate`, `ServiceName`, `Environment`, `ReleaseVersion`, `Description`, `is_demonstration_data` | Simulated release timestamps for pre/post deployment comparison |

## 3. Analytical Marts (`analytics/dbt/models/marts/`)

- `mart_daily_cloud_cost` / `daily_cloud_cost`: Daily `total_billed_cost`, `total_effective_cost`, `gross_usage_billed_cost`, `purchase_and_tax_billed_cost`, `credits_and_adjustments_billed_cost`, `is_contiguous_window`.
- `mart_monthly_cloud_cost` / `monthly_cloud_cost`: Monthly expenditure by `dataset_scope`, `provider_name`, `billing_currency`.
- `mart_provider_cost`: Provider-level cost totals separated by `dataset_scope` and `billing_currency`.
- `mart_service_cost` / `service_cost_analysis`: Service-level expenditure and active day counts.
- `mart_resource_cost` / `mart_resource_spend`: Resource-level expenditure preserving unattributed rows (`has_resource_id = FALSE`).
- `cost_allocation`: Reconciled spend by `business_unit`, `team_cost_center`, `environment`, `resource_ownership`, and `allocation_method`.
- `unit_economics` & `mart_unit_economics`: Daily `cost_per_premium_user`, `cost_per_active_user`, `cost_per_api_call` (demo telemetry) and consumption-unit breakdown.
- `mart_anomaly_features` & `mart_anomaly_results`: Daily lag/rolling features and statistical anomaly flags; Isolation Forest results saved in `data/analytics/anomaly_results_*.parquet`.
