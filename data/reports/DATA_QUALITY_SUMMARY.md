# FinOpsFlow Phase 2 — Data Quality & Inspection Summary

Generated directly from raw secondary datasets under `data/raw/` (all source files preserved read-only).

## 1. Inspected Datasets Overview

| Dataset Key | Classification | Rows | Columns | Full-Row Dupes | Validation | Ingestion (s) |
|---|---|---:|---:|---:|---|---:|
| `focus_sample_100k` | `anonymized_real_world_sample` | 100,000 | 44 | 0 | PASS | 2.0244 |
| `azure_ea_actual` | `ea_demo_account_sample` | 135,253 | 55 | 0 | PASS | 2.9876 |
| `azure_ea_amortized` | `ea_demo_account_sample` | 135,271 | 55 | 0 | PASS | 2.8172 |
| `azure_ea_focus_1_0` | `ea_demo_account_sample` | 135,272 | 96 | 0 | PASS | 4.6318 |
| `ref_pricing_units` | `supplementary_reference_data` | 383 | 4 | 0 | PASS | 0.0024 |
| `ref_regions` | `supplementary_reference_data` | 500 | 3 | 0 | PASS | 0.0041 |
| `ref_services` | `supplementary_reference_data` | 397 | 9 | 0 | PASS | 0.0056 |
| `ref_resource_types` | `supplementary_reference_data` | 2,013 | 9 | 0 | PASS | 0.0232 |
| `ref_commitment_eligibility` | `supplementary_reference_data` | 99,224 | 3 | 0 | PASS | 0.0837 |
| `ref_instance_size_flexibility` | `supplementary_reference_data` | 1,386 | 3 | 0 | PASS | 0.0093 |

## 2. Dataset-to-Feature Compatibility Matrix

| Feature | Required Columns | Available Columns | Feasibility |
|---|---|---|---|
| Daily cloud cost | Date, Cost | FOCUS: ChargePeriodStart, EffectiveCost, BilledCost (31 distinct days); Azure EA: Date, CostInBillingCurrency (19 distinct days) | **Feasible** |
| Service-wise cost | Service, Cost | FOCUS: ServiceName, ServiceCategory, EffectiveCost; Azure EA: MeterCategory, ConsumedService, CostInBillingCurrency | **Feasible** |
| Resource-wise cost | Resource ID, Cost | FOCUS: ResourceId (91.55% non-null), EffectiveCost; Azure EA: ResourceId, ResourceName, CostInBillingCurrency | **Feasible (report unattributed rows explicitly)** |
| Cost allocation (Environment / Business Unit) | Allocation Tags / CostCenter, Cost | FOCUS: Tags JSON keys ['application', 'environment', 'business_unit', 'org', 'env']; Azure EA: Tags, CostCenter, ResourceGroup | **Partially Feasible (untagged rows tracked separately)** |
| Cost anomaly detection (Isolation Forest) | Historical daily cost observations, service/provider | FOCUS: 31 distinct daily dates (30 contiguous in Sept 2024), ProviderName, ServiceCategory, EffectiveCost | **Feasible (short 30-day window documented)** |
| Cost forecasting (Linear Regression vs baseline) | Sufficient historical cost observations | FOCUS: 31 distinct dates (30 contiguous Sept 2024 days); Azure EA: 19 contiguous June 2024 days | **Partially Feasible (short-horizon 1-7d evaluation only; 30d/multi-month unsupported)** |
| Cost per usage unit & Cost per GB-Month | Cost, Usage Quantity, Unit | FOCUS: EffectiveCost, ConsumedQuantity, ConsumedUnit (GB-Months, Hours, Requests, GB); Azure EA: CostInBillingCurrency, Quantity, UnitOfMeasure + PricingUnits.csv | **Feasible (grouped strictly by matching unit)** |
| Cost per 1,000 API Calls | Allocated cloud cost, Genuine API call count | FOCUS: ConsumedUnit='Requests' / 'API Requests' (cloud-metered only); No application gateway telemetry | **Partially Feasible (cloud-metered request units only)** |
| Cost per Active User / Premium User | Cost, Genuine matching user activity | None (no user telemetry in billing datasets) | **Unavailable (requires matching org telemetry)** |

## 3. Observed Limitations by Billing Dataset

### `focus_sample_100k`
- Dataset is an anonymized public FOCUS 1.0 sample; it is already standardized and does not preserve native raw AWS/GCP/OCI billing schemas.
- Short temporal coverage: only 31 distinct daily dates in 'ChargePeriodStart'. Sufficient for short-term statistical/ML evaluation, NOT sufficient for multi-month seasonality or 30-day forward reliability.
- Non-contiguous calendar dates detected in 'ChargePeriodStart': 163 calendar days absent between min and max date.
- Highly skewed provider representation; sparse providers: Oracle (683 rows), Google Cloud (2 rows).
- 9 columns have >=50% missing values: AvailabilityZone, ChargeClass, CommitmentDiscountCategory, CommitmentDiscountId, CommitmentDiscountName, CommitmentDiscountStatus, CommitmentDiscountType, ResourceName, ResourceType
- No matching application user activity (DAU/Premium Users), deployment events, or runtime CPU/memory utilization telemetry is present in this dataset.

### `azure_ea_actual`
- Dataset originates from a Microsoft Enterprise Agreement (EA) demo account, not production enterprise billing.
- Short temporal coverage: only 19 distinct daily dates in 'Date'. Sufficient for short-term statistical/ML evaluation, NOT sufficient for multi-month seasonality or 30-day forward reliability.
- 13 columns have >=50% missing values: MeterRegion, AdditionalInfo, ServiceInfo1, ServiceInfo2, ReservationId, ReservationName, ProductOrderId, ProductOrderName, Term, AvailabilityZone...
- No matching application user activity (DAU/Premium Users), deployment events, or runtime CPU/memory utilization telemetry is present in this dataset.

### `azure_ea_amortized`
- Dataset originates from a Microsoft Enterprise Agreement (EA) demo account, not production enterprise billing.
- Short temporal coverage: only 19 distinct daily dates in 'Date'. Sufficient for short-term statistical/ML evaluation, NOT sufficient for multi-month seasonality or 30-day forward reliability.
- 13 columns have >=50% missing values: MeterRegion, AdditionalInfo, ServiceInfo1, ServiceInfo2, ReservationId, ReservationName, ProductOrderId, ProductOrderName, Term, AvailabilityZone...
- No matching application user activity (DAU/Premium Users), deployment events, or runtime CPU/memory utilization telemetry is present in this dataset.

### `azure_ea_focus_1_0`
- Dataset originates from a Microsoft Enterprise Agreement (EA) demo account, not production enterprise billing.
- Short temporal coverage: only 19 distinct daily dates in 'ChargePeriodStart'. Sufficient for short-term statistical/ML evaluation, NOT sufficient for multi-month seasonality or 30-day forward reliability.
- 27 columns have >=50% missing values: ChargeClass, CommitmentDiscountCategory, CommitmentDiscountId, CommitmentDiscountName, CommitmentDiscountStatus, CommitmentDiscountType, x_BilledCostInUsd, x_ContractedCostInUsd, x_CustomerId, x_CustomerName...
- No matching application user activity (DAU/Premium Users), deployment events, or runtime CPU/memory utilization telemetry is present in this dataset.
