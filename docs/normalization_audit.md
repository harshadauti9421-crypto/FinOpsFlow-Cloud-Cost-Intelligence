# FinOpsFlow — Normalization Audit Report

Source artifacts: `data/reports/normalization_audit.json`, `data/reports/mapping_report_focus_sample_100k.json`, `data/reports/mapping_report_azure_ea_demo.json`, `data/reports/mapping_report_demo_aws_cur_fixture.json`.

## 1. Distinction Between Validation and Raw Normalization

FinOpsFlow explicitly separates:
1. **FOCUS 1.0 Compliance Validation (`focus_sample_100k`):** The FinOps Foundation sample is already FOCUS 1.0 formatted upstream; FinOpsFlow validates its schema, domain values, and timestamps without claiming raw provider conversion.
2. **Raw Provider-to-FOCUS Normalization:** Demonstrated on:
   - Official Microsoft Azure Enterprise Agreement (EA) native exports (`EA-Cost-Actual.csv` + `EA-Cost-Amortized.csv` + reference lookups).
   - Clearly labelled AWS CUR 1.0 demonstration fixture (`data/raw/aws/demo_aws_cur_fixture.csv`).

## 2. Azure EA Native -> FOCUS 1.0 Financial Reconciliation

| Metric | FinOpsFlow Mapped Output | Official Microsoft `EA-Cost-FOCUS_1.0.csv` | Difference |
|---|---:|---:|---:|
| Row Count | `135,272` | `135,272` | `0` |
| `BilledCost` Sum (USD) | `$35,445.8590` | `$35,445.8590` | **`$0.0000`** |
| `EffectiveCost` Sum (USD) | `$36,040.5961` | `$36,040.5961` | **`$0.0000`** |
| `ListCost` Sum (USD) | `$35,426.9595` | — | Computed via `PayGPrice * Quantity` |
| `ContractedCost` Sum (USD) | `$35,426.2031` | — | Computed via `UnitPrice * Quantity` |

## 3. AWS CUR Demonstration Fixture -> FOCUS 1.0 Audit

- **Input Fixture:** `data/raw/aws/demo_aws_cur_fixture.csv` (`8` rows; demonstration fixture only, excluded from primary analytics totals)
- **Output Parquet:** `data/normalized/demo_aws_cur_fixture_focus_1_0.parquet` (`8` rows, `23` columns)
- **Unsupported Raw Source Columns Logged:** `["aws_custom_legacy_tag"]` (1 column not part of FOCUS 1.0 core schema)
- **Unmapped Optional FOCUS Columns:** `24` optional FOCUS 1.0 columns absent from minimal fixture
- **Financial Reconciliation:**
  - Pre-normalization `lineItem/UnblendedCost` sum: `$35.1000`
  - Post-normalization `BilledCost` sum: `$35.1000` (`diff = $0.0000`)
  - Post-normalization `EffectiveCost` sum (usage + RI + SavingsPlan amortized rows): `$46.9500`
- **Financial Mapping Rule Enforced:** `UnblendedCost` is mapped to `BilledCost` and NEVER blindly copied to `EffectiveCost` on commitment-covered (`DiscountedUsage` / `SavingsPlanCoveredUsage`) or non-usage rows (`Credit`, `Refund`, `Tax`, `Fee`).
