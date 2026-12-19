"""Generate clearly labelled demonstration user-activity telemetry and deployment events.

IMPORTANT TRANSPARENCY NOTICE:
Public cloud billing exports (FOCUS-Sample-Data and Microsoft EA Demo) do not
contain internal application user counts, API gateway logs, or CI/CD deployment
timestamps. This module creates a separate, clearly labelled DEMONSTRATION
telemetry dataset under data/telemetry/ aligned to the billing calendar dates so
unit economics (Cost per Premium User, Cost per Active User, Cost per API Call)
and deployment impact analysis can be demonstrated end-to-end without pretending
the telemetry is real production customer activity.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
TELEMETRY_DIR = PROJECT_ROOT / "data" / "telemetry"


def generate_demo_telemetry_and_deployments(
    telemetry_dir: Path = TELEMETRY_DIR,
    seed: int = 42,
) -> Dict[str, Path]:
    """Create deterministic, clearly labelled demonstration telemetry & deployment CSVs."""
    telemetry_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    rows = []
    scope_configs = [
        {
            "dataset_scope": "focus_sandbox_multi_cloud_anonymized",
            "dates": pd.date_range("2024-09-01", "2024-09-30", freq="D"),
            "environments": ["prod", "dev"],
            "regions": ["US East (N. Virginia)", "West US 2"],
            "deploy_date": pd.Timestamp("2024-09-15"),
        },
        {
            "dataset_scope": "microsoft_ea_demo_account",
            "dates": pd.date_range("2024-06-01", "2024-06-19", freq="D"),
            "environments": ["Untagged"],
            "regions": ["East US", "West US"],
            "deploy_date": pd.Timestamp("2024-06-10"),
        },
    ]

    for cfg in scope_configs:
        for dt in cfg["dates"]:
            is_post_deploy = dt >= cfg["deploy_date"]
            is_weekend = dt.weekday() >= 5
            weekend_factor = 0.84 if is_weekend else 1.0
            deploy_api_bump = 1.18 if is_post_deploy else 1.0

            for env in cfg["environments"]:
                env_factor = 1.0 if env in {"prod", "Untagged"} else 0.35
                for region in cfg["regions"]:
                    reg_factor = 0.60 if region in {"US East (N. Virginia)", "East US"} else 0.40
                    for user_type in ("premium", "free"):
                        if user_type == "premium":
                            base_users = int(round(420 * env_factor * reg_factor * weekend_factor + rng.integers(-18, 25)))
                            api_per_user = 145 * deploy_api_bump + rng.normal(0, 8)
                            storage_per_user_gb = 2.4 + rng.normal(0, 0.15)
                            compute_per_user = 0.85 * deploy_api_bump + rng.normal(0, 0.05)
                        else:
                            base_users = int(round(1250 * env_factor * reg_factor * weekend_factor + rng.integers(-40, 55)))
                            api_per_user = 38 * deploy_api_bump + rng.normal(0, 4)
                            storage_per_user_gb = 0.45 + rng.normal(0, 0.05)
                            compute_per_user = 0.18 * deploy_api_bump + rng.normal(0, 0.02)

                        active_users = max(10, base_users)
                        total_api_calls = max(100, int(round(active_users * max(5.0, api_per_user))))
                        storage_gb = round(max(1.0, active_users * max(0.1, storage_per_user_gb)), 2)
                        compute_usage = round(max(0.5, active_users * max(0.05, compute_per_user)), 2)

                        rows.append(
                            {
                                "dataset_scope": cfg["dataset_scope"],
                                "ActivityDate": dt.strftime("%Y-%m-%d"),
                                "UserType": user_type,
                                "ActiveUsers": active_users,
                                "TotalAPICalls": total_api_calls,
                                "StorageUsageGB": storage_gb,
                                "ComputeUsage": compute_usage,
                                "Environment": env,
                                "Region": region,
                                "is_demonstration_data": True,
                                "data_classification": "DEMONSTRATION_SYNTHETIC_TELEMETRY",
                            }
                        )

    telemetry_df = pd.DataFrame(rows)
    telemetry_path = telemetry_dir / "demo_user_activity_telemetry.csv"
    telemetry_df.to_csv(telemetry_path, index=False)

    deployments_df = pd.DataFrame(
        [
            {
                "deployment_id": "DEP-2024-09-15-ML-API",
                "dataset_scope": "focus_sandbox_multi_cloud_anonymized",
                "DeploymentDate": "2024-09-15",
                "ServiceName": "AmazonEC2",
                "Environment": "prod",
                "ReleaseVersion": "v2.4.0",
                "Description": "Simulated release: inference & caching microservice scale-out (DEMONSTRATION EVENT)",
                "is_demonstration_data": True,
                "data_classification": "DEMONSTRATION_DEPLOYMENT_EVENT",
            },
            {
                "deployment_id": "DEP-2024-09-22-STORAGE",
                "dataset_scope": "focus_sandbox_multi_cloud_anonymized",
                "DeploymentDate": "2024-09-22",
                "ServiceName": "AmazonS3",
                "Environment": "prod",
                "ReleaseVersion": "v2.5.0",
                "Description": "Simulated release: analytics tiering & snapshot pipeline (DEMONSTRATION EVENT)",
                "is_demonstration_data": True,
                "data_classification": "DEMONSTRATION_DEPLOYMENT_EVENT",
            },
            {
                "deployment_id": "DEP-2024-06-10-AZ-AKS",
                "dataset_scope": "microsoft_ea_demo_account",
                "DeploymentDate": "2024-06-10",
                "ServiceName": "Azure Kubernetes Service",
                "Environment": "Untagged",
                "ReleaseVersion": "v1.8.0",
                "Description": "Simulated release: cluster node-pool autoscaler update (DEMONSTRATION EVENT)",
                "is_demonstration_data": True,
                "data_classification": "DEMONSTRATION_DEPLOYMENT_EVENT",
            },
        ]
    )
    deployments_path = telemetry_dir / "demo_deployment_events.csv"
    deployments_df.to_csv(deployments_path, index=False)

    readme_path = telemetry_dir / "README.md"
    readme_path.write_text(
        "# FinOpsFlow Demonstration Telemetry & Deployment Events\n\n"
        "> **IMPORTANT DISCLOSURE:** The files in this directory (`demo_user_activity_telemetry.csv` and\n"
        "> `demo_deployment_events.csv`) are **clearly labelled demonstration datasets** created solely because\n"
        "> publicly available cloud billing datasets (`FOCUS-Sample-Data` and `Microsoft FinOps Toolkit EA Demo`)\n"
        "> do not contain internal customer user activity, API call volumes, or CI/CD deployment dates.\n\n"
        "- Every row carries `is_demonstration_data=True` and `data_classification=DEMONSTRATION_*`.\n"
        "- These files are NEVER presented as genuine production customer activity.\n"
        "- Unit economics supports both **Strict Billing-Only Mode** (user metrics marked `unavailable`) and\n"
        "  **Demonstration Telemetry Mode** (explicitly labelled `[Demo Telemetry]`).\n",
        encoding="utf-8",
    )

    return {
        "telemetry_csv": telemetry_path,
        "deployments_csv": deployments_path,
        "readme": readme_path,
    }


if __name__ == "__main__":
    out = generate_demo_telemetry_and_deployments()
    print("Generated demo telemetry:", {k: str(v) for k, v in out.items()})
