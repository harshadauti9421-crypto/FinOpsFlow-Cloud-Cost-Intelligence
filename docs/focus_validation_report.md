# FinOpsFlow — FOCUS 1.0 Validation Report

Generated from `data_engineering/focus_normalization/focus_schema.py` and `data/reports/schema_validation_*.json`.

## 1. Primary Billing Dataset: `focus_sample_100k`

- **Source:** FinOps Foundation `FOCUS-Sample-Data` (`focus_sample_100000.csv.gz`)
- **FOCUS Version:** `1.0`
- **Rows Validated:** `100,000` | **Columns:** `54` (44 native FOCUS 1.0 columns + 4 tag helper columns + 6 lineage/DQ flags)
- **Structural Validation Status:** **PASS (`is_structurally_valid = true`)**
- **Missing Required FOCUS 1.0 Columns:** `0` (`[]`)
- **Charge Period Order Violations (`ChargePeriodEnd < ChargePeriodStart`):** `0`

### Business-Rule & Completeness Findings (Preserved for Audit)
- **`BillingCurrency` Non-Null Violations:** `4` rows had null `BillingCurrency` upstream (flagged as `MISSING_BILLING_CURRENCY`; preserved rather than fabricated).
- **`ChargeCategory` Casing Normalization:** `2` rows had lowercase `'usage'` normalized to canonical `'Usage'`; `0` invalid `ChargeCategory` values remain.
- **`PricingCategory` Casing Variant:** `2` rows contain lowercase `'standard'` (flagged as `INVALID_PRICING_CATEGORY` in audit output).
- **`EffectiveCost == 0` with `BilledCost != 0`:** `61,920` rows in upstream `FOCUS-Sample-Data` carry `EffectiveCost == 0` while `BilledCost != 0`; both columns are preserved without alteration.
- **Negative `BilledCost` on `Usage` Rows:** `1,509` rows carry negative `BilledCost` under `ChargeCategory == 'Usage'` (total negative cost rows across all categories = `1,925`). Preserved for financial reconciliation.
- **Total Flagged Audit Rows:** `1,515` (all preserved in Parquet and DuckDB so totals reconcile to `$1,426.9224` BilledCost and `$914.6000` EffectiveCost).

## 2. Native Azure EA Demo Mapping: `azure_ea_demo`

- **Source:** Microsoft FinOps Toolkit v15 (`EA-Cost-Actual.csv` + `EA-Cost-Amortized.csv` + reference tables)
- **Rows Validated:** `135,272` | **Columns:** `60`
- **Structural Validation Status:** **PASS (`is_structurally_valid = true`)**
- **Missing Required Columns:** `0` | **Non-Null Violations:** `0` | **Period Order Violations:** `0`
- **Negative Usage BilledCost Rows:** `40,143` (preserved for reconciliation against Microsoft's official `EA-Cost-FOCUS_1.0.csv`: `BilledCost diff = $0.0000`, `EffectiveCost diff = $0.0000`).

## 3. Raw AWS CUR Demonstration Fixture: `demo_aws_cur_fixture`

- **Source:** `data/raw/aws/demo_aws_cur_fixture.csv` (8 clearly labelled demonstration rows; excluded from primary analytics totals)
- **Structural Validation Status:** **PASS (`is_structurally_valid = true`)**
- **Missing Required Columns:** `0` | **Period Order Violations:** `0`
- **`EffectiveCost` Nulls:** `4` rows (`Credit`, `Refund`, `Tax`, `Fee`) intentionally left null rather than blindly copying `UnblendedCost` without commitment/amortization metadata.
