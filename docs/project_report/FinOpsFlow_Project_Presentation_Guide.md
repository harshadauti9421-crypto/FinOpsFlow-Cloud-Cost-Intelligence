# FinOpsFlow — Project Presentation Guide (Slide-by-Slide Walkthrough)

Use this guide for a 10–15 minute academic or internship mentor presentation.

---

## Slide 1: Title & Core Value Proposition
- **Project:** FinOpsFlow — Cloud Cost Intelligence & Unit Economics Engine
- **One-Line Pitch:** Transforms standardized multi-cloud billing exports (FOCUS 1.0) into reconciled financial analytics, unit economics, anomaly intelligence, and executive visuals using Python, Arrow/Parquet, DuckDB, dbt Core, scikit-learn, Plotly, and Streamlit.

## Slide 2: Business Problem
- Cloud bills are huge and fragmented across AWS (`UnblendedCost`, `DiscountedUsage`) and Azure (`Actual` vs `Amortized` EA exports).
- Traditional billing consoles show *total spend*, but cannot answer:
  - What does it cost to serve one Premium User or 1,000 API Calls?
  - How do credits/adjustments bridge gross spend to net invoiced spend?
  - Which days, services, or resources spiked unexpectedly?
  - Did a release coincide with a jump in cost per user?

## Slide 3: Authentic Datasets & Scope Isolation
- **Primary Billing Dataset:** FinOps Foundation FOCUS 1.0 Sample (`focus_sample_100000.csv.gz`, 100,000 rows: `94,351` AWS, `4,964` Microsoft Azure, `683` Oracle, `2` Google Cloud; `99,315` AWS+Azure MVP rows). Plus `1,000,000` genuine AWS rows for scalability benchmarking.
- **Native Provider Normalization:** Microsoft FinOps Toolkit v15 Azure EA Actual + Amortized (`135,272` rows, reconciling within `$0.0000` against Microsoft's official `EA-Cost-FOCUS_1.0.csv`), plus an 8-row AWS CUR demonstration fixture.
- **Transparency Rule:** Unrelated organizations (`focus_sandbox_multi_cloud_anonymized` and `microsoft_ea_demo_account`) are strictly partitioned by `dataset_scope`. Demonstration telemetry (`data/telemetry/`) is explicitly labelled `is_demonstration_data = True`.

## Slide 4: System Architecture & Data Pipeline
- Show the 6-layer architecture: Read-Only Raw -> Cleaning/Validation + `aws/` & `azure/` Snappy Parquet -> FOCUS 1.0 Standardization -> DuckDB + dbt Core (37 models, 76 tests) -> Unit Economics, Isolation Forest & Alerts -> 8-Page Streamlit Dashboard.

## Slide 5: Financial Engineering Safeguards
- **Negative Cost Preservation:** Preserves `1,925` negative credit/adjustment rows in `focus_sample_100k` and `40,143` in `azure_ea_actual`.
- **BilledCost vs EffectiveCost Separation:** Never blindly copies AWS `UnblendedCost` to `EffectiveCost`.
- **Zero Join Multiplication:** Pre-aggregates telemetry to `(dataset_scope, charge_date)` 1:1 grain (`assert_unit_economics_no_multiplication`).
- **100% Allocation Reconciliation:** Every cost allocation method reconciles to the source cost pool (`diff < $0.01`).

## Slide 6: Unit Economics & Visual Cost Flow (Live Demo)
- Walk through **Executive Overview**, **Unit Economics** (`usage_based`, `direct`, `equal`), and **Cost Allocation** (**Sankey** `Provider -> Service -> BU -> Allocation -> Unit Economics` + **Waterfall** `Gross Usage -> Purchases/Tax -> Credits -> Net Total`).

## Slide 7: ML Anomaly Detection, Deployment Impact & Alerts (Live Demo)
- Show **Anomaly Detection** (4 Isolation Forest days on `focus_sample_100k`, plus Service/Resource/Provider Z-score tabs and Webhook Test Mode).
- Show **Deployment Impact** (observed pre/post comparison + clearly labelled `+40%` cost-per-customer demonstration triage scenario).

## Slide 8: Testing, Benchmarks & Takeaways
- **Testing:** `76/76` dbt schema & financial reconciliation tests PASS; `44/44` Pytest tests PASS.
- **Performance:** `1M` genuine rows ingested, cleaned, and written to `66.25 MB` Snappy Parquet in `46.15s`; DuckDB queries run in `57–143 ms`.
- **Next Steps:** Connect live AWS CUR 2.0 / Azure Cost Management exports and production API gateway telemetry.
