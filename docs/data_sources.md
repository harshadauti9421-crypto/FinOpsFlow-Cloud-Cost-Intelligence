# FinOpsFlow — Dataset Sources & Provenance Registry

Last Verified: 2026-12-13

| Dataset Name | Provider / Scope | Source URL | Download Date | File Format | License / Restrictions | Classification | Authenticity |
|---|---|---|---|---|---|---|---|
| FinOps Foundation FOCUS 1.0 Sample (100,000 rows) | FinOps Foundation (FOCUS Working Group) | https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data | 2026-12-13 | GZIP CSV | CC BY 4.0 | `anonymized_real_world_sample` | Real (Anonymized) |
| Microsoft FinOps Toolkit EA Cost Actual (Demo Account) | Microsoft Corporation (FinOps Toolkit v15) | https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data | 2026-12-13 | CSV | MIT | `ea_demo_account_sample` | Official Provider Demo Export |
| Microsoft FinOps Toolkit EA Cost Amortized (Demo Account) | Microsoft Corporation (FinOps Toolkit v15) | https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data | 2026-12-13 | CSV | MIT | `ea_demo_account_sample` | Official Provider Demo Export |
| Microsoft FinOps Toolkit EA Cost FOCUS 1.0 (Demo Account) | Microsoft Corporation (FinOps Toolkit v15) | https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data | 2026-12-13 | CSV | MIT | `ea_demo_account_sample` | Official Provider Demo Export |
| Microsoft FinOps Toolkit PricingUnits Reference | Microsoft Corporation (FinOps Toolkit v15) | https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data | 2026-12-13 | CSV | MIT | `supplementary_reference_data` | Official Reference Lookup |
| Microsoft FinOps Toolkit Regions Reference | Microsoft Corporation (FinOps Toolkit v15) | https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data | 2026-12-13 | CSV | MIT | `supplementary_reference_data` | Official Reference Lookup |
| Microsoft FinOps Toolkit Services Reference | Microsoft Corporation (FinOps Toolkit v15) | https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data | 2026-12-13 | CSV | MIT | `supplementary_reference_data` | Official Reference Lookup |
| Microsoft FinOps Toolkit ResourceTypes Reference | Microsoft Corporation (FinOps Toolkit v15) | https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data | 2026-12-13 | CSV | MIT | `supplementary_reference_data` | Official Reference Lookup |
| Microsoft FinOps Toolkit CommitmentDiscountEligibility Reference | Microsoft Corporation (FinOps Toolkit v15) | https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data | 2026-12-13 | CSV | MIT | `supplementary_reference_data` | Official Reference Lookup |
| Microsoft FinOps Toolkit InstanceSizeFlexibility Reference | Microsoft Corporation (FinOps Toolkit v15) | https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data | 2026-12-13 | CSV | MIT | `supplementary_reference_data` | Official Reference Lookup |
| FinOps Foundation FOCUS 1.0 Full Table Slice (1,000,000 Genuine Rows) | FinOps Foundation (AWS, Microsoft, Oracle, GCP) | https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data/blob/main/FOCUS-1.0/focus_data_table.csv.gz | 2026-12-13 | GZIP CSV | CC BY 4.0 | `anonymized_real_world_sample` | Real (Anonymized, 1M Slice) |
| AWS CUR Filtered Export Templates (`accounts.csv`, `query.sql`) | AWS Samples | https://github.com/aws-samples/sample-cur-filtered-data-exports | 2026-12-13 | CSV / SQL | MIT-0 | `schema_template_and_reference` | Official AWS Schema Template (Raw CUR requires account access) |
| Reference FX Rates (`currency_rates.csv`) | FinOpsFlow Reference | Local static reference table | 2026-12-13 | CSV | CC0 / Internal Reference | `reference_fx_rates` | Static Display FX Reference Only |
| `demo_aws_cur_fixture.csv` | FinOpsFlow Demo Fixture | Local demonstration fixture | 2026-12-14 | CSV | Internal Demo | `demonstration_raw_fixture` | **Small Demonstration Fixture (8 rows — NOT production AWS CUR)** |
| `demo_deployment_events.csv` | FinOpsFlow Demo Telemetry | Local demonstration generator | 2026-12-13 | CSV | Internal Demo | `demonstration_telemetry` | **Demonstration Data (Synthetic — NOT Real Production Activity)** |
| `demo_user_activity_telemetry.csv` | FinOpsFlow Demo Telemetry | Local demonstration generator | 2026-12-13 | CSV | Internal Demo | `demonstration_telemetry` | **Demonstration Data (Synthetic — NOT Real Production Activity)** |

## Availability & Access Limitations

- **Raw AWS Cost and Usage Report (CUR / CUR 2.0):** Genuine AWS CUR exports require an active AWS Management/Payer Account and S3 export configuration. AWS does not host public raw customer CUR files. Genuine anonymized AWS billing records (94,351 rows in the 100K sample; 900K+ rows in the 1M slice) are analyzed via the FinOps Foundation FOCUS-Sample-Data repository, and FinOpsFlow provides a full AWS CUR 1.0/2.0 ingestion and FOCUS 1.0 mapping engine (`map_aws_cur_dataframe`).
- **Application User Telemetry & Deployment Logs:** Cloud billing exports do not contain internal Daily Active Users (DAU), Premium Users, API gateway calls, or CI/CD deployment dates. FinOpsFlow preserves a strict separation between real billing datasets and the clearly labelled demonstration telemetry dataset in `data/telemetry/`.
