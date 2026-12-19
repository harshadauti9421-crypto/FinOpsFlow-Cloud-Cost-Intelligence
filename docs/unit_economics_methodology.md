# FinOpsFlow — Unit Economics & Cost Allocation Methodology

## 1. Two-Tier Transparency Model (`unit_economics/engine.py`)

FinOpsFlow explicitly separates billing-only unit metrics from telemetry-dependent unit metrics:

1. **Strict Billing-Only Mode (`compute_unit_economics_summary`):**
   - **Cost per Attributed Resource:** `SUM(billed_cost WHERE has_resource_id) / COUNT(DISTINCT resource_id)` (`$0.0574/resource` across `44,603` resources in `focus_sample_100k`). Account-level unattributed spend (`-$1,131.2663` across `8,455` rows) is reported separately rather than smeared onto arbitrary resources.
   - **Cost per GB-Month, Cost per vCPU-Hour, Cost per 1,000 Cloud-Metered Requests:** Grouped strictly by matching `ConsumedUnit` with `consumed_quantity > 0`.
   - **User-Level Metrics:** Explicitly marked `unavailable` when only billing exports are considered.

2. **Demonstration Telemetry Mode (`compute_telemetry_unit_economics`):**
   - Integrates DuckDB `daily_cloud_cost` with clearly labelled demonstration telemetry (`data/telemetry/demo_user_activity_telemetry.csv`, `is_demonstration_data = TRUE`) at strict **1:1 `(dataset_scope, charge_date)` grain**, eliminating many-to-many join duplication (enforced by dbt test `assert_unit_economics_no_multiplication.sql`).
   - **Cost per Premium User:** `Allocated Premium Infrastructure Cost / Daily Active Premium Users`
   - **Cost per Active User:** `Total Daily Infrastructure Cost / Daily Active Users`
   - **Cost per API Call:** `Total Daily Infrastructure Cost / Total API Calls`

## 2. Cost Allocation Methods & 100% Reconciliation

1. **Usage-Based Allocation (`usage_based`):** Splits daily infrastructure cost by `Premium API Calls / Total API Calls`.
2. **Direct Allocation (`direct`):** Assigns tagged `prod` environment spend directly to the Premium tier when environment tags exist, falling back to `usage_based` on untagged scopes (`azure_ea_demo`) or net-credit inversion days.
3. **Equal Split Fallback (`equal`):** Explicitly labelled 50% / 50% split fallback.

Every method verifies `allocated_premium_cost + allocated_non_premium_cost == total_cost_pool` (`diff < 0.01`).

## 3. Deployment Impact & +40% Demonstration Scenario (`analytics/deployment_impact.py`)

- Compares pre- vs post-deployment daily expenditure, active users, API calls, Cost per Active User, Cost per Premium User, and service/resource cost shifts across a configurable `±window_days` window.
- Includes `build_40pct_cost_per_customer_demo_scenario()`, a clearly labelled simulated demonstration scenario showing a `+40.0%` post-deployment increase in cost per customer alongside service drivers and FinOps triage steps, without presenting temporal correlation as causal proof.
