# FinOpsFlow — Internship Mentor Q&A Preparation Guide

This guide prepares you to answer technical, domain, and architectural questions confidently during a formal mentor review.

---

### Q1: Why did you choose DuckDB and dbt Core instead of Spark or PostgreSQL?
**Answer:** Our dataset scale is 100K–1M rows locally. DuckDB is an in-process columnar OLAP database that scans Snappy Parquet directly and executes complex group-bys in **57–143 ms** (`0.0741s` on 1M rows) without running a Spark cluster or external DB server. Pairing it with **dbt Core (`dbt-duckdb`)** gives us modular SQL lineage (staging -> intermediate -> facts/dims -> marts) and **76 automated schema and financial reconciliation tests**. If the project later scales past single-node memory, the same dbt SQL models can target Snowflake, BigQuery, or Databricks with minimal refactoring.

### Q2: Why did you NOT delete negative values during data cleaning?
**Answer:** In cloud billing, negative numbers are valid financial events—AWS/Azure credits, refunds, commitment true-ups, and usage re-rating adjustments. Dropping `BilledCost < 0` would overstate net cloud expenditure and break invoice reconciliation. In `cleaner.py`, we explicitly preserve negative rows (`1,925` rows in `focus_sample_100k` and `40,143` rows in `azure_ea_actual`), flag them with `dq_has_negative_billed_cost`, and verify reconciliation in both the Waterfall bridge and dbt tests.

### Q3: What is the difference between `BilledCost` and `EffectiveCost` in FOCUS 1.0?
**Answer:** `BilledCost` reflects what appears on the cloud invoice in that period (cash/invoice basis—e.g., an upfront Reserved Instance purchase appears as a large `Purchase` charge on day 1). `EffectiveCost` reflects the **amortized** cost after spreading upfront commitment purchases across daily usage and applying discounts. In our Azure EA normalizer (`normalizer.py`), `Actual` rows populate `BilledCost`, `Amortized` rows populate `EffectiveCost`, and both reconcile within `$0.0000` of Microsoft's official `EA-Cost-FOCUS_1.0.csv`. For AWS CUR, `map_aws_cur_dataframe` explicitly avoids copying `UnblendedCost` to `EffectiveCost` on commitment-covered rows if amortization columns are missing.

### Q4: How did you prevent many-to-many join duplication when computing Unit Economics?
**Answer:** Telemetry (`demo_user_activity_telemetry.csv`) has multiple rows per day across `(Environment, Region, UserType)`, while `fact_cloud_cost` has thousands of billing line items per day. Joining them directly would multiply cloud costs. Instead, in `analytics/dbt/models/marts/unit_economics.sql`, we aggregate `daily_cloud_cost` and `fact_user_telemetry` independently to **1:1 `(dataset_scope, charge_date)` grain** before performing a `LEFT JOIN`, and enforce zero cost inflation with the dbt singular test `assert_unit_economics_no_multiplication.sql`.

### Q5: Are the user-level Unit Economics (`Cost per Premium User`) and the `+40%` deployment spike real customer metrics?
**Answer:** No—and we disclose that transparently everywhere in the UI, code, and docs. Public billing exports (`FOCUS-Sample-Data` and Microsoft EA Demo) do not include internal Daily Active Users, API gateway traffic, or CI/CD deployment dates. Therefore, FinOpsFlow supports **Strict Billing-Only Mode** (marking user metrics `unavailable` while still computing `Cost per Attributed Resource`, `Cost per GB-Month`, and `Cost per vCPU-Hour`) AND **Demonstration Telemetry Mode** (`data/telemetry/` with `is_demonstration_data = True`). Similarly, the `+40%` deployment impact scenario is explicitly labelled as a simulated demonstration scenario.

### Q6: Why did your Linear Regression model lose to the Historical Average baseline on Net Billed Cost, and why is MAPE `None`?
**Answer:** Two real analytical reasons: (1) `focus_sample_100k` only has `30` contiguous days in Sept 2024 with large negative credit days (`-$52.91` on Sept 12, `-$41.61` on Sept 30), so simple linear features cannot predict discretionary credit postings; (2) **MAPE divides by actual cost**, which breaks or explodes near zero/negative actuals. Our `_safe_mape` guard intentionally returns `None` when any test actual `<= 0` rather than reporting misleading percentages. On the companion strictly-positive `gross_usage_billed_cost` series, Linear Regression outperformed the baseline (`MAE $31.28` vs `$46.58`, `MAPE 29.29%`).

### Q7: How does your Anomaly Detection avoid false accusations of "cloud waste" or "fraud"?
**Answer:** In `detector.py`, Isolation Forest (`StandardScaler` + `IsolationForest(n_estimators=200, contamination=0.13, random_state=42)`) is combined with 7-day rolling averages, 1.5× IQR, and Z-score checks. Every flagged day, service, or resource outputs a plain-English explanation, expected baseline, anomaly score, and investigation steps—explicitly noting that statistical deviation is an **investigation signal**, never proof of fraud or billing error.

### Q8: How do you handle `ResourceId` nulls or `Untagged` resources in Cost Allocation?
**Answer:** We never invent missing `ResourceId`s or tags. Missing `ResourceId`s are preserved as `has_resource_id = FALSE` (`UNATTRIBUTED_NO_RESOURCE_ID` in `fact_cloud_cost`, `8,455` rows totaling `-$1,131.27` in `focus_sample_100k`), and `cost_allocation.sql` classifies rows into `Direct (Tagged Ownership)`, `Usage-Attributed (ResourceId Only)`, or `Equal / Unallocated Shared Pool` so 100% of expenditure reconciles (`assert_cost_allocation_reconciles.sql`).

### Q9: How is the Webhook Alerting system secured and tested?
**Answer:** `reporting/alerts.py` reads `FINOPSFLOW_WEBHOOK_URL` strictly from environment variables (never hardcoded or committed to Git), supports `test_mode=True` dry-runs when no webhook is configured, deduplicates alerts via SHA-256 event keys against `logs/alert_notifications.jsonl`, and catches HTTP/timeout errors gracefully without crashing the dashboard.

### Q10: What happens if a user uploads an unknown CSV or switches currency?
**Answer:** `handle_billing_upload` validates extension (`.csv`/`.csv.gz`/`.parquet`), file size (`<= 50 MB`), and path traversal, profiles missing values/duplicates, and returns structured schema errors if columns do not match FOCUS 1.0 or Azure EA. For currencies, all DuckDB data stays in native `USD`, and display conversions (`INR`, `EUR`, `GBP`, `JPY`) multiply cleanly via `data/reference/currency_rates.csv` without ever summing mixed currencies together.
