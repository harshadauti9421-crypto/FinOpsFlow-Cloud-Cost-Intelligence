# FinOpsFlow — Dataset Inspection Report

Generated: 2026-12-13T06:48:27.977680+00:00

Every dataset stored under `data/raw/`, `data/reference/`, and `data/telemetry/` is inspected read-only below.

## 1. Summary Table

| Dataset | Format | Rows | Columns | Date Range | Currency | Full-Row Dupes | Classification |
|---|---|---:|---:|---|---|---:|---|
| `focus_sample_100k` | GZIP CSV (.csv.gz) | 100,000 | 44 | 2024-03-01 to 2024-10-01 (3d) | USD, MISSING | 0 | Anonymized & Already FOCUS 1.0 Standardized Real-World Sample |
| `azure_ea_actual` | CSV (.csv) | 135,253 | 55 | 2024-06-01 to 2024-06-19 (19d) | USD | 0 | Official Provider Raw Demonstration Export (Native Azure EA Schema) |
| `azure_ea_amortized` | CSV (.csv) | 135,271 | 55 | 2024-06-01 to 2024-06-19 (19d) | USD | 0 | Official Provider Raw Demonstration Export (Native Azure EA Schema) |
| `azure_ea_focus_1_0` | CSV (.csv) | 135,272 | 96 | 2024-06-01 to 2024-06-01 (1d) | USD | 0 | Official Provider Demonstration Export (Pre-Standardized FOCUS 1.0) |
| `ref_pricing_units` | CSV (.csv) | 383 | 4 | N/A (Reference) | N/A | 0 | Official Reference Lookup Table |
| `ref_regions` | CSV (.csv) | 500 | 3 | N/A (Reference) | N/A | 0 | Official Reference Lookup Table |
| `ref_services` | CSV (.csv) | 397 | 9 | N/A (Reference) | N/A | 0 | Official Reference Lookup Table |
| `ref_resource_types` | CSV (.csv) | 2,013 | 9 | N/A (Reference) | N/A | 0 | Official Reference Lookup Table |
| `ref_commitment_eligibility` | CSV (.csv) | 99,224 | 3 | N/A (Reference) | N/A | 0 | Official Reference Lookup Table |
| `ref_instance_size_flexibility` | CSV (.csv) | 1,386 | 3 | N/A (Reference) | N/A | 0 | Official Reference Lookup Table |
| `focus_sample_1m_real` | GZIP CSV (.csv.gz) | 1,000,000 | 44 | 2024-09-01 00:00:00 to 2024-09-30 23:00:00 | USD | Streamed slice | Anonymized & Already FOCUS 1.0 Standardized Real-World Sample (Scalability Slice) |
| `demo_deployment_events.csv` | CSV | 3 | 9 | 2024-06-10 to 2024-09-22 (3 distinct days) | N/A (Activity / Event Telemetry) | 0 | Demonstration Data (Clearly Labelled Synthetic Telemetry — NOT production customer data) |
| `demo_user_activity_telemetry.csv` | CSV | 316 | 11 | 2024-06-01 to 2024-09-30 (49 distinct days) | N/A (Activity / Event Telemetry) | 0 | Demonstration Data (Clearly Labelled Synthetic Telemetry — NOT production customer data) |

## 2. Detailed Dataset Profiles

### FinOps Foundation FOCUS 1.0 Sample (100,000 rows) (`focus_sample_100k`)

- **Original Source URL:** https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data
- **Local File:** `focus_sample_100000.csv.gz` (9,173,495 bytes, SHA-256: `76e9158659d40cde...`)
- **File Format:** GZIP CSV
- **Classification:** Anonymized & Already FOCUS 1.0 Standardized Real-World Sample
- **Row Count × Column Count:** 100,000 × 44
- **Full-Row Duplicates:** 0 | **PK Duplicates:** 0
- **Currencies Observed:** {'USD': 99996, 'MISSING': 4}
- **Date Coverage:** `{"BillingPeriodStart": {"min": "2024-03-01 08:00:00", "max": "2024-10-01 00:00:00", "distinct_dates": 3, "expected_calendar_span_days": 215, "missing_calendar_days_in_span": 212}, "BillingPeriodEnd": {"min": "2024-03-31 07:00:00", "max": "2024-11-01 00:00:00", "distinct_dates": 3, "expected_calendar_span_days": 216, "missing_calendar_days_in_span": 213}, "ChargePeriodStart": {"min": "2024-03-21 03:00:00", "max": "2024-09-30 23:00:00", "distinct_dates": 31, "expected_calendar_span_days": 194, "missing_calendar_days_in_span": 163}, "ChargePeriodEnd": {"min": "2024-03-21 04:00:00", "max": "2024-10-01 00:00:00", "distinct_dates": 32, "expected_calendar_span_days": 195, "missing_calendar_days_in_span": 163}}`
- **Column Names (44):** `AvailabilityZone, BilledCost, BillingAccountId, BillingAccountName, BillingCurrency, BillingPeriodEnd, BillingPeriodStart, ChargeCategory, ChargeClass, ChargeDescription, ChargeFrequency, ChargePeriodEnd, ChargePeriodStart, CommitmentDiscountCategory, CommitmentDiscountId, CommitmentDiscountName, CommitmentDiscountStatus, CommitmentDiscountType, ConsumedQuantity, ConsumedUnit, ContractedCost, ContractedUnitPrice, EffectiveCost, InvoiceIssuerName, ListCost, ListUnitPrice, PricingCategory, PricingQuantity, PricingUnit, ProviderName, PublisherName, RegionId, RegionName, ResourceId, ResourceName, ResourceType, ServiceCategory, Id, ServiceName, SkuId, SkuPriceId, SubAccountId, SubAccountName, Tags`
- **Data Types:** `{"AvailabilityZone": "object", "BilledCost": "float64", "BillingAccountId": "string", "BillingAccountName": "string", "BillingCurrency": "string", "BillingPeriodEnd": "object", "BillingPeriodStart": "object", "ChargeCategory": "object", "ChargeClass": "float64", "ChargeDescription": "object", "ChargeFrequency": "object", "ChargePeriodEnd": "object", "ChargePeriodStart": "object", "CommitmentDiscountCategory": "object", "CommitmentDiscountId": "string", "CommitmentDiscountName": "object", "CommitmentDiscountStatus": "object", "CommitmentDiscountType": "object", "ConsumedQuantity": "float64", "ConsumedUnit": "object", "ContractedCost": "float64", "ContractedUnitPrice": "float64", "EffectiveCost": "float64", "InvoiceIssuerName": "object", "ListCost": "float64", "ListUnitPrice": "float64", "PricingCategory": "object", "PricingQuantity": "float64", "PricingUnit": "object", "ProviderName": "string", "PublisherName": "string", "RegionId": "string", "RegionName": "object", "ResourceId": "string", "ResourceName": "object", "ResourceType": "object", "ServiceCategory": "string", "Id": "string", "ServiceName": "string", "SkuId": "string", "SkuPriceId": "string", "SubAccountId": "string", "SubAccountName": "object", "Tags": "string"}`
- **Columns with Missing Values (33/44):** `{"AvailabilityZone": 89370, "BillingAccountName": 685, "BillingCurrency": 4, "ChargeClass": 100000, "ChargeDescription": 1, "ChargeFrequency": 2, "CommitmentDiscountCategory": 99757, "CommitmentDiscountId": 99757, "CommitmentDiscountName": 99985, "CommitmentDiscountStatus": 99757, "CommitmentDiscountType": 99757, "ConsumedQuantity": 291, "ConsumedUnit": 291, "ContractedCost": 683, "ContractedUnitPrice": 689, "InvoiceIssuerName": 2, "ListCost": 6, "ListUnitPrice": 108, "PricingCategory": 683, "PricingQuantity": 6, "PricingUnit": 6, "PublisherName": 12, "RegionId": 689, "RegionName": 400, "ResourceId": 8455, "ResourceName": 95036, "ResourceType": 79858, "ServiceCategory": 27, "SkuId": 7, "SkuPriceId": 971, "SubAccountId": 1, "SubAccountName": 2, "Tags": 31342}`
- **Potential Data Quality Issues & Limitations:**
  - Dataset is an anonymized public FOCUS 1.0 sample; it is already standardized and does not preserve native raw AWS/GCP/OCI billing schemas.
  - Short temporal coverage: only 31 distinct daily dates in 'ChargePeriodStart'. Sufficient for short-term statistical/ML evaluation, NOT sufficient for multi-month seasonality or 30-day forward reliability.
  - Non-contiguous calendar dates detected in 'ChargePeriodStart': 163 calendar days absent between min and max date.
  - Highly skewed provider representation; sparse providers: Oracle (683 rows), Google Cloud (2 rows).
  - 9 columns have >=50% missing values: AvailabilityZone, ChargeClass, CommitmentDiscountCategory, CommitmentDiscountId, CommitmentDiscountName, CommitmentDiscountStatus, CommitmentDiscountType, ResourceName, ResourceType
  - No matching application user activity (DAU/Premium Users), deployment events, or runtime CPU/memory utilization telemetry is present in this dataset.

### Microsoft FinOps Toolkit EA Cost Actual (Demo Account) (`azure_ea_actual`)

- **Original Source URL:** https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data
- **Local File:** `EA-Cost-Actual.csv` (141,330,529 bytes, SHA-256: `a160e290eac2774a...`)
- **File Format:** CSV
- **Classification:** Official Provider Raw Demonstration Export (Native Azure EA Schema)
- **Row Count × Column Count:** 135,253 × 55
- **Full-Row Duplicates:** 0 | **PK Duplicates:** None
- **Currencies Observed:** {'USD': 135253}
- **Date Coverage:** `{"Date": {"min": "2024-06-01 00:00:00", "max": "2024-06-19 00:00:00", "distinct_dates": 19, "expected_calendar_span_days": 19, "missing_calendar_days_in_span": 0}, "BillingPeriodStartDate": {"min": "2024-06-01 00:00:00", "max": "2024-06-01 00:00:00", "distinct_dates": 1, "expected_calendar_span_days": 1, "missing_calendar_days_in_span": 0}, "BillingPeriodEndDate": {"min": "2024-06-30 00:00:00", "max": "2024-06-30 00:00:00", "distinct_dates": 1, "expected_calendar_span_days": 1, "missing_calendar_days_in_span": 0}}`
- **Column Names (55):** `InvoiceSectionName, AccountName, AccountOwnerId, SubscriptionId, SubscriptionName, ResourceGroup, ResourceLocation, Date, ProductName, MeterCategory, MeterSubCategory, MeterId, MeterName, MeterRegion, UnitOfMeasure, Quantity, EffectivePrice, CostInBillingCurrency, CostCenter, ConsumedService, ResourceId, Tags, OfferId, AdditionalInfo, ServiceInfo1, ServiceInfo2, ResourceName, ReservationId, ReservationName, UnitPrice, ProductOrderId, ProductOrderName, Term, PublisherType, PublisherName, ChargeType, Frequency, PricingModel, AvailabilityZone, BillingAccountId, BillingAccountName, BillingCurrencyCode, BillingPeriodStartDate, BillingPeriodEndDate, BillingProfileId, BillingProfileName, InvoiceSectionId, IsAzureCreditEligible, PartNumber, PayGPrice, PlanName, ServiceFamily, CostAllocationRuleName, benefitId, benefitName`
- **Data Types:** `{"InvoiceSectionName": "object", "AccountName": "object", "AccountOwnerId": "object", "SubscriptionId": "string", "SubscriptionName": "object", "ResourceGroup": "object", "ResourceLocation": "object", "Date": "object", "ProductName": "object", "MeterCategory": "object", "MeterSubCategory": "object", "MeterId": "string", "MeterName": "object", "MeterRegion": "object", "UnitOfMeasure": "object", "Quantity": "float64", "EffectivePrice": "float64", "CostInBillingCurrency": "float64", "CostCenter": "object", "ConsumedService": "object", "ResourceId": "string", "Tags": "string", "OfferId": "object", "AdditionalInfo": "object", "ServiceInfo1": "float64", "ServiceInfo2": "object", "ResourceName": "object", "ReservationId": "string", "ReservationName": "object", "UnitPrice": "float64", "ProductOrderId": "object", "ProductOrderName": "object", "Term": "float64", "PublisherType": "object", "PublisherName": "object", "ChargeType": "object", "Frequency": "object", "PricingModel": "object", "AvailabilityZone": "float64", "BillingAccountId": "string", "BillingAccountName": "object", "BillingCurrencyCode": "object", "BillingPeriodStartDate": "object", "BillingPeriodEndDate": "object", "BillingProfileId": "string", "BillingProfileName": "object", "InvoiceSectionId": "string", "IsAzureCreditEligible": "bool", "PartNumber": "string", "PayGPrice": "float64", "PlanName": "object", "ServiceFamily": "object", "CostAllocationRuleName": "object", "benefitId": "string", "benefitName": "object"}`
- **Columns with Missing Values (22/55):** `{"ResourceGroup": 248, "MeterSubCategory": 7311, "MeterRegion": 79140, "UnitOfMeasure": 22, "Tags": 1937, "OfferId": 1, "AdditionalInfo": 76904, "ServiceInfo1": 135253, "ServiceInfo2": 131877, "ResourceName": 248, "ReservationId": 134635, "ReservationName": 134635, "ProductOrderId": 134569, "ProductOrderName": 134569, "Term": 134611, "PublisherName": 618, "AvailabilityZone": 135253, "InvoiceSectionId": 135253, "PlanName": 618, "CostAllocationRuleName": 52909, "benefitId": 134569, "benefitName": 134569}`
- **Potential Data Quality Issues & Limitations:**
  - Dataset originates from a Microsoft Enterprise Agreement (EA) demo account, not production enterprise billing.
  - Short temporal coverage: only 19 distinct daily dates in 'Date'. Sufficient for short-term statistical/ML evaluation, NOT sufficient for multi-month seasonality or 30-day forward reliability.
  - 13 columns have >=50% missing values: MeterRegion, AdditionalInfo, ServiceInfo1, ServiceInfo2, ReservationId, ReservationName, ProductOrderId, ProductOrderName, Term, AvailabilityZone...
  - No matching application user activity (DAU/Premium Users), deployment events, or runtime CPU/memory utilization telemetry is present in this dataset.

### Microsoft FinOps Toolkit EA Cost Amortized (Demo Account) (`azure_ea_amortized`)

- **Original Source URL:** https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data
- **Local File:** `EA-Cost-Amortized.csv` (141,354,091 bytes, SHA-256: `b5ea66ea220a5eba...`)
- **File Format:** CSV
- **Classification:** Official Provider Raw Demonstration Export (Native Azure EA Schema)
- **Row Count × Column Count:** 135,271 × 55
- **Full-Row Duplicates:** 0 | **PK Duplicates:** None
- **Currencies Observed:** {'USD': 135271}
- **Date Coverage:** `{"Date": {"min": "2024-06-01 00:00:00", "max": "2024-06-19 00:00:00", "distinct_dates": 19, "expected_calendar_span_days": 19, "missing_calendar_days_in_span": 0}, "BillingPeriodStartDate": {"min": "2024-06-01 00:00:00", "max": "2024-06-01 00:00:00", "distinct_dates": 1, "expected_calendar_span_days": 1, "missing_calendar_days_in_span": 0}, "BillingPeriodEndDate": {"min": "2024-06-30 00:00:00", "max": "2024-06-30 00:00:00", "distinct_dates": 1, "expected_calendar_span_days": 1, "missing_calendar_days_in_span": 0}}`
- **Column Names (55):** `InvoiceSectionName, AccountName, AccountOwnerId, SubscriptionId, SubscriptionName, ResourceGroup, ResourceLocation, Date, ProductName, MeterCategory, MeterSubCategory, MeterId, MeterName, MeterRegion, UnitOfMeasure, Quantity, EffectivePrice, CostInBillingCurrency, CostCenter, ConsumedService, ResourceId, Tags, OfferId, AdditionalInfo, ServiceInfo1, ServiceInfo2, ResourceName, ReservationId, ReservationName, UnitPrice, ProductOrderId, ProductOrderName, Term, PublisherType, PublisherName, ChargeType, Frequency, PricingModel, AvailabilityZone, BillingAccountId, BillingAccountName, BillingCurrencyCode, BillingPeriodStartDate, BillingPeriodEndDate, BillingProfileId, BillingProfileName, InvoiceSectionId, IsAzureCreditEligible, PartNumber, PayGPrice, PlanName, ServiceFamily, CostAllocationRuleName, benefitId, benefitName`
- **Data Types:** `{"InvoiceSectionName": "object", "AccountName": "object", "AccountOwnerId": "object", "SubscriptionId": "string", "SubscriptionName": "object", "ResourceGroup": "object", "ResourceLocation": "object", "Date": "object", "ProductName": "object", "MeterCategory": "object", "MeterSubCategory": "object", "MeterId": "string", "MeterName": "object", "MeterRegion": "object", "UnitOfMeasure": "object", "Quantity": "float64", "EffectivePrice": "float64", "CostInBillingCurrency": "float64", "CostCenter": "object", "ConsumedService": "object", "ResourceId": "string", "Tags": "string", "OfferId": "object", "AdditionalInfo": "object", "ServiceInfo1": "float64", "ServiceInfo2": "object", "ResourceName": "object", "ReservationId": "string", "ReservationName": "object", "UnitPrice": "float64", "ProductOrderId": "object", "ProductOrderName": "object", "Term": "float64", "PublisherType": "object", "PublisherName": "object", "ChargeType": "object", "Frequency": "object", "PricingModel": "object", "AvailabilityZone": "float64", "BillingAccountId": "string", "BillingAccountName": "object", "BillingCurrencyCode": "object", "BillingPeriodStartDate": "object", "BillingPeriodEndDate": "object", "BillingProfileId": "string", "BillingProfileName": "object", "InvoiceSectionId": "string", "IsAzureCreditEligible": "bool", "PartNumber": "string", "PayGPrice": "float64", "PlanName": "object", "ServiceFamily": "object", "CostAllocationRuleName": "object", "benefitId": "string", "benefitName": "object"}`
- **Columns with Missing Values (26/55):** `{"SubscriptionId": 19, "ResourceGroup": 266, "MeterSubCategory": 7311, "MeterId": 19, "MeterRegion": 79140, "UnitOfMeasure": 22, "CostCenter": 19, "Tags": 1955, "OfferId": 19, "AdditionalInfo": 76922, "ServiceInfo1": 135271, "ServiceInfo2": 131895, "ResourceName": 247, "ReservationId": 134654, "ReservationName": 134654, "ProductOrderId": 134569, "ProductOrderName": 134569, "Term": 134611, "PublisherName": 636, "AvailabilityZone": 135271, "InvoiceSectionId": 135271, "PartNumber": 19, "PlanName": 636, "CostAllocationRuleName": 52927, "benefitId": 134569, "benefitName": 134569}`
- **Potential Data Quality Issues & Limitations:**
  - Dataset originates from a Microsoft Enterprise Agreement (EA) demo account, not production enterprise billing.
  - Short temporal coverage: only 19 distinct daily dates in 'Date'. Sufficient for short-term statistical/ML evaluation, NOT sufficient for multi-month seasonality or 30-day forward reliability.
  - 13 columns have >=50% missing values: MeterRegion, AdditionalInfo, ServiceInfo1, ServiceInfo2, ReservationId, ReservationName, ProductOrderId, ProductOrderName, Term, AvailabilityZone...
  - No matching application user activity (DAU/Premium Users), deployment events, or runtime CPU/memory utilization telemetry is present in this dataset.

### Microsoft FinOps Toolkit EA Cost FOCUS 1.0 (Demo Account) (`azure_ea_focus_1_0`)

- **Original Source URL:** https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data
- **Local File:** `EA-Cost-FOCUS_1.0.csv` (204,354,862 bytes, SHA-256: `9b192e205da384ca...`)
- **File Format:** CSV
- **Classification:** Official Provider Demonstration Export (Pre-Standardized FOCUS 1.0)
- **Row Count × Column Count:** 135,272 × 96
- **Full-Row Duplicates:** 0 | **PK Duplicates:** None
- **Currencies Observed:** {'USD': 135272}
- **Date Coverage:** `{"BillingPeriodStart": {"min": "2024-06-01 00:00:00+00:00", "max": "2024-06-01 00:00:00+00:00", "distinct_dates": 1, "expected_calendar_span_days": 1, "missing_calendar_days_in_span": 0}, "BillingPeriodEnd": {"min": "2024-07-01 00:00:00+00:00", "max": "2024-07-01 00:00:00+00:00", "distinct_dates": 1, "expected_calendar_span_days": 1, "missing_calendar_days_in_span": 0}, "ChargePeriodStart": {"min": "2024-06-01 00:00:00+00:00", "max": "2024-06-19 00:00:00+00:00", "distinct_dates": 19, "expected_calendar_span_days": 19, "missing_calendar_days_in_span": 0}, "ChargePeriodEnd": {"min": "2024-06-02 00:00:00+00:00", "max": "2024-06-20 00:00:00+00:00", "distinct_dates": 19, "expected_calendar_span_days": 19, "missing_calendar_days_in_span": 0}}`
- **Column Names (96):** `BilledCost, BillingAccountId, BillingAccountName, BillingAccountType, BillingCurrency, BillingPeriodEnd, BillingPeriodStart, ChargeCategory, ChargeClass, ChargeDescription, ChargeFrequency, ChargePeriodEnd, ChargePeriodStart, CommitmentDiscountCategory, CommitmentDiscountId, CommitmentDiscountName, CommitmentDiscountStatus, CommitmentDiscountType, ConsumedQuantity, ConsumedUnit, ContractedCost, ContractedUnitPrice, EffectiveCost, InvoiceIssuerName, ListCost, ListUnitPrice, PricingCategory, PricingQuantity, PricingUnit, ProviderName, PublisherName, RegionId, RegionName, ResourceId, ResourceName, ResourceType, ServiceCategory, ServiceName, SkuId, SkuPriceId, SubAccountId, SubAccountName, SubAccountType, Tags, x_AccountId, x_AccountName, x_AccountOwnerId, x_BilledCostInUsd, x_BilledUnitPrice, x_BillingAccountId, x_BillingAccountName, x_BillingExchangeRate, x_BillingExchangeRateDate, x_BillingProfileId, x_BillingProfileName, x_ContractedCostInUsd, x_CostAllocationRuleName, x_CostCenter, x_CustomerId, x_CustomerName, x_EffectiveCostInUsd, x_EffectiveUnitPrice, x_InvoiceId, x_InvoiceIssuerId, x_InvoiceSectionId, x_InvoiceSectionName, x_ListCostInUsd, x_PartnerCreditApplied, x_PartnerCreditRate, x_PricingBlockSize, x_PricingCurrency, x_PricingSubcategory, x_PricingUnitDescription, x_PublisherCategory, x_PublisherId, x_ResellerId, x_ResellerName, x_ResourceGroupName, x_ResourceType, x_ServicePeriodEnd, x_ServicePeriodStart, x_SkuDescription, x_SkuDetails, x_SkuIsCreditEligible, x_SkuMeterCategory, x_SkuMeterId, x_SkuMeterName, x_SkuMeterSubcategory, x_SkuOfferId, x_SkuOrderId, x_SkuOrderName, x_SkuPartNumber, x_SkuRegion, x_SkuServiceFamily, x_SkuTerm, x_SkuTier`
- **Data Types:** `{"BilledCost": "float64", "BillingAccountId": "string", "BillingAccountName": "string", "BillingAccountType": "object", "BillingCurrency": "string", "BillingPeriodEnd": "object", "BillingPeriodStart": "object", "ChargeCategory": "object", "ChargeClass": "float64", "ChargeDescription": "object", "ChargeFrequency": "object", "ChargePeriodEnd": "object", "ChargePeriodStart": "object", "CommitmentDiscountCategory": "object", "CommitmentDiscountId": "string", "CommitmentDiscountName": "object", "CommitmentDiscountStatus": "object", "CommitmentDiscountType": "object", "ConsumedQuantity": "float64", "ConsumedUnit": "object", "ContractedCost": "float64", "ContractedUnitPrice": "float64", "EffectiveCost": "float64", "InvoiceIssuerName": "object", "ListCost": "float64", "ListUnitPrice": "float64", "PricingCategory": "object", "PricingQuantity": "float64", "PricingUnit": "object", "ProviderName": "string", "PublisherName": "string", "RegionId": "string", "RegionName": "object", "ResourceId": "string", "ResourceName": "object", "ResourceType": "object", "ServiceCategory": "string", "ServiceName": "string", "SkuId": "string", "SkuPriceId": "string", "SubAccountId": "string", "SubAccountName": "object", "SubAccountType": "object", "Tags": "string", "x_AccountId": "int64", "x_AccountName": "object", "x_AccountOwnerId": "object", "x_BilledCostInUsd": "float64", "x_BilledUnitPrice": "float64", "x_BillingAccountId": "int64", "x_BillingAccountName": "object", "x_BillingExchangeRate": "int64", "x_BillingExchangeRateDate": "object", "x_BillingProfileId": "int64", "x_BillingProfileName": "object", "x_ContractedCostInUsd": "float64", "x_CostAllocationRuleName": "object", "x_CostCenter": "object", "x_CustomerId": "float64", "x_CustomerName": "float64", "x_EffectiveCostInUsd": "float64", "x_EffectiveUnitPrice": "float64", "x_InvoiceId": "float64", "x_InvoiceIssuerId": "float64", "x_InvoiceSectionId": "int64", "x_InvoiceSectionName": "object", "x_ListCostInUsd": "float64", "x_PartnerCreditApplied": "float64", "x_PartnerCreditRate": "float64", "x_PricingBlockSize": "int64", "x_PricingCurrency": "object", "x_PricingSubcategory": "object", "x_PricingUnitDescription": "object", "x_PublisherCategory": "object", "x_PublisherId": "object", "x_ResellerId": "float64", "x_ResellerName": "float64", "x_ResourceGroupName": "object", "x_ResourceType": "object", "x_ServicePeriodEnd": "float64", "x_ServicePeriodStart": "float64", "x_SkuDescription": "object", "x_SkuDetails": "object", "x_SkuIsCreditEligible": "bool", "x_SkuMeterCategory": "object", "x_SkuMeterId": "object", "x_SkuMeterName": "object", "x_SkuMeterSubcategory": "object", "x_SkuOfferId": "object", "x_SkuOrderId": "object", "x_SkuOrderName": "object", "x_SkuPartNumber": "object", "x_SkuRegion": "object", "x_SkuServiceFamily": "float64", "x_SkuTerm": "float64", "x_SkuTier": "float64"}`
- **Columns with Missing Values (46/96):** `{"ChargeClass": 135272, "ChargeDescription": 19, "CommitmentDiscountCategory": 134569, "CommitmentDiscountId": 134569, "CommitmentDiscountName": 134569, "CommitmentDiscountStatus": 134570, "CommitmentDiscountType": 134569, "ConsumedQuantity": 1, "ConsumedUnit": 1, "PublisherName": 637, "SkuId": 19, "SubAccountId": 19, "SubAccountType": 19, "Tags": 1956, "x_BilledCostInUsd": 135272, "x_ContractedCostInUsd": 135272, "x_CostAllocationRuleName": 52928, "x_CostCenter": 19, "x_CustomerId": 135272, "x_CustomerName": 135272, "x_EffectiveCostInUsd": 135272, "x_InvoiceId": 135272, "x_InvoiceIssuerId": 135272, "x_ListCostInUsd": 135272, "x_PartnerCreditApplied": 135272, "x_PartnerCreditRate": 135272, "x_PricingUnitDescription": 22, "x_ResellerId": 135272, "x_ResellerName": 135272, "x_ResourceGroupName": 267, "x_ServicePeriodEnd": 135272, "x_ServicePeriodStart": 135272, "x_SkuDescription": 19, "x_SkuDetails": 76923, "x_SkuMeterCategory": 19, "x_SkuMeterId": 19, "x_SkuMeterName": 19, "x_SkuMeterSubcategory": 7330, "x_SkuOfferId": 20, "x_SkuOrderId": 134569, "x_SkuOrderName": 134569, "x_SkuPartNumber": 19, "x_SkuRegion": 79159, "x_SkuServiceFamily": 135272, "x_SkuTerm": 134611, "x_SkuTier": 135272}`
- **Potential Data Quality Issues & Limitations:**
  - Dataset originates from a Microsoft Enterprise Agreement (EA) demo account, not production enterprise billing.
  - Short temporal coverage: only 19 distinct daily dates in 'ChargePeriodStart'. Sufficient for short-term statistical/ML evaluation, NOT sufficient for multi-month seasonality or 30-day forward reliability.
  - 27 columns have >=50% missing values: ChargeClass, CommitmentDiscountCategory, CommitmentDiscountId, CommitmentDiscountName, CommitmentDiscountStatus, CommitmentDiscountType, x_BilledCostInUsd, x_ContractedCostInUsd, x_CustomerId, x_CustomerName...
  - No matching application user activity (DAU/Premium Users), deployment events, or runtime CPU/memory utilization telemetry is present in this dataset.

### Microsoft FinOps Toolkit PricingUnits Reference (`ref_pricing_units`)

- **Original Source URL:** https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data
- **Local File:** `PricingUnits.csv` (11,922 bytes, SHA-256: `3d4993bcf88478e9...`)
- **File Format:** CSV
- **Classification:** Official Reference Lookup Table
- **Row Count × Column Count:** 383 × 4
- **Full-Row Duplicates:** 0 | **PK Duplicates:** 0
- **Currencies Observed:** N/A
- **Date Coverage:** `{}`
- **Column Names (4):** `UnitOfMeasure, AccountTypes, PricingBlockSize, DistinctUnits`
- **Data Types:** `{"UnitOfMeasure": "object", "AccountTypes": "object", "PricingBlockSize": "int64", "DistinctUnits": "object"}`
- **Columns with Missing Values (0/4):** `{}`
- **Potential Data Quality Issues & Limitations:**
  - Reference table validated cleanly with no critical schema issues.

### Microsoft FinOps Toolkit Regions Reference (`ref_regions`)

- **Original Source URL:** https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data
- **Local File:** `Regions.csv` (18,189 bytes, SHA-256: `2360a41289f3ddfc...`)
- **File Format:** CSV
- **Classification:** Official Reference Lookup Table
- **Row Count × Column Count:** 500 × 3
- **Full-Row Duplicates:** 0 | **PK Duplicates:** 0
- **Currencies Observed:** N/A
- **Date Coverage:** `{}`
- **Column Names (3):** `OriginalValue, RegionId, RegionName`
- **Data Types:** `{"OriginalValue": "object", "RegionId": "object", "RegionName": "object"}`
- **Columns with Missing Values (0/3):** `{}`
- **Potential Data Quality Issues & Limitations:**
  - Reference table validated cleanly with no critical schema issues.

### Microsoft FinOps Toolkit Services Reference (`ref_services`)

- **Original Source URL:** https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data
- **Local File:** `Services.csv` (55,292 bytes, SHA-256: `80235d6246554988...`)
- **File Format:** CSV
- **Classification:** Official Reference Lookup Table
- **Row Count × Column Count:** 397 × 9
- **Full-Row Duplicates:** 0 | **PK Duplicates:** 0
- **Currencies Observed:** N/A
- **Date Coverage:** `{}`
- **Column Names (9):** `ConsumedService, ResourceType, ServiceName, ServiceCategory, ServiceSubcategory, PublisherName, PublisherType, Environment, ServiceModel`
- **Data Types:** `{"ConsumedService": "object", "ResourceType": "object", "ServiceName": "object", "ServiceCategory": "object", "ServiceSubcategory": "object", "PublisherName": "object", "PublisherType": "object", "Environment": "object", "ServiceModel": "object"}`
- **Columns with Missing Values (1/9):** `{"ConsumedService": 2}`
- **Potential Data Quality Issues & Limitations:**
  - Reference table validated cleanly with no critical schema issues.

### Microsoft FinOps Toolkit ResourceTypes Reference (`ref_resource_types`)

- **Original Source URL:** https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data
- **Local File:** `ResourceTypes.csv` (734,930 bytes, SHA-256: `5512e8fdc75cd4ef...`)
- **File Format:** CSV
- **Classification:** Official Reference Lookup Table
- **Row Count × Column Count:** 2,013 × 9
- **Full-Row Duplicates:** 0 | **PK Duplicates:** 0
- **Currencies Observed:** N/A
- **Date Coverage:** `{}`
- **Column Names (9):** `ResourceType, SingularDisplayName, PluralDisplayName, LowerSingularDisplayName, LowerPluralDisplayName, IsPreview, Description, Icon, Links`
- **Data Types:** `{"ResourceType": "object", "SingularDisplayName": "object", "PluralDisplayName": "object", "LowerSingularDisplayName": "object", "LowerPluralDisplayName": "object", "IsPreview": "bool", "Description": "object", "Icon": "object", "Links": "object"}`
- **Columns with Missing Values (2/9):** `{"Description": 1425, "Links": 1782}`
- **Potential Data Quality Issues & Limitations:**
  - 2 columns have >=50% missing values: Description, Links

### Microsoft FinOps Toolkit CommitmentDiscountEligibility Reference (`ref_commitment_eligibility`)

- **Original Source URL:** https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data
- **Local File:** `CommitmentDiscountEligibility.csv` (6,300,889 bytes, SHA-256: `cf92d5ca8d56736a...`)
- **File Format:** CSV
- **Classification:** Official Reference Lookup Table
- **Row Count × Column Count:** 99,224 × 3
- **Full-Row Duplicates:** 0 | **PK Duplicates:** 0
- **Currencies Observed:** N/A
- **Date Coverage:** `{}`
- **Column Names (3):** `MeterId, x_CommitmentDiscountSpendEligibility, x_CommitmentDiscountUsageEligibility`
- **Data Types:** `{"MeterId": "object", "x_CommitmentDiscountSpendEligibility": "object", "x_CommitmentDiscountUsageEligibility": "object"}`
- **Columns with Missing Values (0/3):** `{}`
- **Potential Data Quality Issues & Limitations:**
  - Reference table validated cleanly with no critical schema issues.

### Microsoft FinOps Toolkit InstanceSizeFlexibility Reference (`ref_instance_size_flexibility`)

- **Original Source URL:** https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data
- **Local File:** `InstanceSizeFlexibility.csv` (79,150 bytes, SHA-256: `d2aed3f0e3851ccc...`)
- **File Format:** CSV
- **Classification:** Official Reference Lookup Table
- **Row Count × Column Count:** 1,386 × 3
- **Full-Row Duplicates:** 0 | **PK Duplicates:** 0
- **Currencies Observed:** N/A
- **Date Coverage:** `{}`
- **Column Names (3):** `InstanceSizeFlexibilityGroup, ArmSkuName, Ratio`
- **Data Types:** `{"InstanceSizeFlexibilityGroup": "object", "ArmSkuName": "object", "Ratio": "float64"}`
- **Columns with Missing Values (0/3):** `{}`
- **Potential Data Quality Issues & Limitations:**
  - Reference table validated cleanly with no critical schema issues.

### FinOps Foundation FOCUS 1.0 Full Table Slice (1,000,000 Genuine Rows) (`focus_sample_1m_real`)

- **Original Source URL:** https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data/blob/main/FOCUS-1.0/focus_data_table.csv.gz
- **File Format:** GZIP CSV (.csv.gz)
- **Classification:** Anonymized & Already FOCUS 1.0 Standardized Real-World Sample (Scalability Slice)
- **Row Count × Column Count:** 1,000,000 × 44
- **Provider Breakdown:** `{"AWS": 1000000}`
- **Currencies Observed:** ['USD']
- **Date Range:** 2024-09-01 00:00:00 to 2024-09-30 23:00:00
- **Note:** Streamed directly from upstream `focus_data_table.csv.gz` without synthetic row duplication for 500K/1M+ scalability benchmarking.

### Demonstration Telemetry: `demo_deployment_events.csv`

- **Path:** `data\telemetry\demo_deployment_events.csv`
- **Classification:** Demonstration Data (Clearly Labelled Synthetic Telemetry — NOT production customer data)
- **Row Count × Column Count:** 3 × 9
- **Date Range:** 2024-06-10 to 2024-09-22 (3 distinct days)
- **Columns & Types:** `{"deployment_id": "object", "dataset_scope": "object", "DeploymentDate": "object", "ServiceName": "object", "Environment": "object", "ReleaseVersion": "object", "Description": "object", "is_demonstration_data": "bool", "data_classification": "object"}`
- **Missing Values:** 0 | **Duplicates:** 0
- **Caveat:** Clearly labelled demonstration telemetry created solely because public billing exports do not include internal user activity or deployment timestamps.

## 3. MVP Provider Filtering Verification (`focus_sample_100000.csv.gz`)

- **Total Records Before Filtering:** `100,000`
  - `AWS`: `94,351`
  - `Microsoft` (Azure): `4,964`
  - `Oracle`: `683`
  - `Google Cloud`: `2`
- **AWS + Microsoft Azure MVP Subset:** `99,315` rows (`data/processed/aws/aws_focus_cleaned.parquet` = `94,351`; `data/processed/azure/azure_focus_cleaned.parquet` = `4,964`)
- **Excluded Non-MVP Records:** `685` rows (`683` Oracle + `2` Google Cloud) — preserved in `focus_sample_100k` for full auditability and filtered out when the MVP AWS+Azure filter is enabled.

### Demonstration Telemetry: `demo_user_activity_telemetry.csv`

- **Path:** `data\telemetry\demo_user_activity_telemetry.csv`
- **Classification:** Demonstration Data (Clearly Labelled Synthetic Telemetry — NOT production customer data)
- **Row Count × Column Count:** 316 × 11
- **Date Range:** 2024-06-01 to 2024-09-30 (49 distinct days)
- **Columns & Types:** `{"dataset_scope": "object", "ActivityDate": "object", "UserType": "object", "ActiveUsers": "int64", "TotalAPICalls": "int64", "StorageUsageGB": "float64", "ComputeUsage": "float64", "Environment": "object", "Region": "object", "is_demonstration_data": "bool", "data_classification": "object"}`
- **Missing Values:** 0 | **Duplicates:** 0
- **Caveat:** Clearly labelled demonstration telemetry created solely because public billing exports do not include internal user activity or deployment timestamps.

## 3. MVP Provider Filtering Verification (`focus_sample_100000.csv.gz`)

- **Total Records Before Filtering:** `100,000`
  - `AWS`: `94,351`
  - `Microsoft` (Azure): `4,964`
  - `Oracle`: `683`
  - `Google Cloud`: `2`
- **AWS + Microsoft Azure MVP Subset:** `99,315` rows (`data/processed/aws/aws_focus_cleaned.parquet` = `94,351`; `data/processed/azure/azure_focus_cleaned.parquet` = `4,964`)
- **Excluded Non-MVP Records:** `685` rows (`683` Oracle + `2` Google Cloud) — preserved in `focus_sample_100k` for full auditability and filtered out when the MVP AWS+Azure filter is enabled.
