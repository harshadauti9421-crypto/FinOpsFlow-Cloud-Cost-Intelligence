# FinOpsFlow Demonstration Telemetry & Deployment Events

> **IMPORTANT DISCLOSURE:** The files in this directory (`demo_user_activity_telemetry.csv` and
> `demo_deployment_events.csv`) are **clearly labelled demonstration datasets** created solely because
> publicly available cloud billing datasets (`FOCUS-Sample-Data` and `Microsoft FinOps Toolkit EA Demo`)
> do not contain internal customer user activity, API call volumes, or CI/CD deployment dates.

- Every row carries `is_demonstration_data=True` and `data_classification=DEMONSTRATION_*`.
- These files are NEVER presented as genuine production customer activity.
- Unit economics supports both **Strict Billing-Only Mode** (user metrics marked `unavailable`) and
  **Demonstration Telemetry Mode** (explicitly labelled `[Demo Telemetry]`).
