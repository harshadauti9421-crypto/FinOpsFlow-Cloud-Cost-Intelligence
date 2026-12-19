# FinOpsFlow — Data Quality Report

Source artifacts: `data/reports/phase2_quality_bundle.json`, `data/reports/cleaning_report_*.json`, `data/reports/provider_filter_audit.json`.

## 1. Dataset Integrity Summary

| Dataset Key | Input Rows | Output Rows | Full-Row Dupes | Invalid Flagged | Hard Rejected | Preserved Negative Cost Rows | Currencies |
|---|---:|---:|---:|---:|---:|---:|---|
| `focus_sample_100k` | 100,000 | 100,000 | 0 | 4 (missing currency) | 0 | 1,925 | USD (99,996), MISSING (4) |
| `azure_ea_actual` | 135,253 | 135,253 | 0 | 0 | 0 | 40,143 | USD (135,253) |
| `azure_ea_amortized` | 135,271 | 135,271 | 0 | 0 | 0 | 40,143 | USD (135,271) |

## 2. MVP Provider Filtering Audit (`focus_sample_100000.csv.gz`)

- **Total Records Before Filtering:** `100,000`
  - `AWS`: `94,351` (`94.35%`)
  - `Microsoft` (Azure): `4,964` (`4.96%`)
  - `Oracle`: `683` (`0.68%`)
  - `Google Cloud`: `2` (`0.002%`)
- **MVP Filtered Records (AWS + Microsoft Azure):** `99,315` rows (`99.32%` of sample)
  - Saved separately as `data/processed/aws/aws_focus_cleaned.parquet` (`94,351` rows)
  - Saved separately as `data/processed/azure/azure_focus_cleaned.parquet` (`4,964` rows)
- **Excluded Non-MVP Records:** `685` rows (`683` Oracle + `2` Google Cloud) — preserved in full audit scope and excluded when MVP AWS+Azure filter is active.

## 3. Date Coverage & Missing-Value Highlights

- **`focus_sample_100k`:** `31` distinct charge dates (`2024-03-21` Google Cloud 2-row outlier + contiguous `2024-09-01` to `2024-09-30`, `30` days). `33` of `44` columns contain nulls (e.g., `ChargeClass` 100%, `CommitmentDiscountName` 99.99%, `ResourceName` 95.04%, `ResourceId` 8.46% / `8,455` rows, `Tags` 31.34%).
- **`azure_ea_actual` / `azure_ea_amortized`:** `19` contiguous daily dates (`2024-06-01` to `2024-06-19`). `22` of `55` columns in `EA-Cost-Actual` contain nulls.

## 4. Cleaning Actions Performed (Zero Silent Data Loss)

1. Preserved all original raw files read-only and recorded SHA-256 checksums in `logs/ingestion_ledger.jsonl`.
2. Standardized timestamp columns (`datetime64`) and numeric cost/usage columns (`float64`).
3. Preserved all `1,925` (`focus_sample_100k`) and `40,143` (`azure_ea_actual`) negative cost/credit/adjustment rows.
4. Validated ISO currency codes without combining different currencies.
5. Flagged line-item IQR cost outliers (`dq_is_cost_iqr_outlier`) and missing `ResourceId` rows (`dq_has_resource_id`) without altering financial totals.
