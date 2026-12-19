"""Phase 6 CLI runner: execute ML Anomaly Detection, Forecasting, and Recommendations."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import pandas as pd

from data_engineering.ingestion.dataset_registry import PROJECT_ROOT, REPORTS_DIR
from models.anomaly_detection.detector import (
    detect_provider_level_anomalies,
    detect_resource_level_anomalies,
    detect_service_level_anomalies,
    run_anomaly_detection,
)
from models.forecasting.forecaster import run_cost_forecasting
from models.preprocessing.feature_builder import dataset_scope_slug
from recommendations.engine import generate_recommendations


ANALYTICS_DIR = PROJECT_ROOT / "data" / "analytics"


def run_phase6_pipeline(
    reports_dir: Path = REPORTS_DIR,
    analytics_dir: Path = ANALYTICS_DIR,
) -> Dict[str, Any]:
    """Run all Phase 6 ML models and recommendation rules across both scopes."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    analytics_dir.mkdir(parents=True, exist_ok=True)
    output: Dict[str, Any] = {}

    for scope_key in ("focus_sample_100k", "azure_ea_demo"):
        anom = run_anomaly_detection(scope_key)
        svc_anoms = detect_service_level_anomalies(scope_key)
        res_anoms = detect_resource_level_anomalies(scope_key)
        prov_anoms = detect_provider_level_anomalies(scope_key)
        fcst = run_cost_forecasting(scope_key)
        recs = generate_recommendations(scope_key, anomaly_result=anom)

        slug = dataset_scope_slug(scope_key)
        if anom.get("records"):
            anom_df = pd.DataFrame(anom["records"])
            anom_df.to_parquet(
                analytics_dir / f"anomaly_results_{slug}.parquet",
                engine="pyarrow",
                compression="snappy",
                index=False,
            )
        (analytics_dir / f"anomaly_summary_{slug}.json").write_text(
            json.dumps(
                {
                    "daily_anomalies": anom,
                    "service_anomalies": svc_anoms[:50],
                    "resource_anomalies": res_anoms[:50],
                    "provider_anomalies": prov_anoms[:50],
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        output[scope_key] = {
            "anomaly_detection": anom,
            "service_anomalies_count": len(svc_anoms),
            "resource_anomalies_count": len(res_anoms),
            "provider_anomalies_count": len(prov_anoms),
            "cost_forecasting": fcst,
            "recommendations": recs,
        }

    (reports_dir / "phase6_ml_and_recommendations.json").write_text(
        json.dumps(output, indent=2), encoding="utf-8"
    )
    return output


if __name__ == "__main__":
    res = run_phase6_pipeline()
    print("Phase 6 ML & Recommendations Complete:")
    for key, payload in res.items():
        anom = payload["anomaly_detection"]
        fcst = payload["cost_forecasting"]
        recs = payload["recommendations"]
        net_ev = fcst["primary_net_billed"]["evaluation"]
        gross_ev = fcst["companion_gross_usage"]["evaluation"]
        print(f"=== {key} ({anom['dataset_scope']}) ===")
        print(
            f"  Anomaly Detection: obs={anom['observation_count']}, anomalies={anom['anomaly_count']}, "
            f"IQR outliers={anom['statistical_baselines']['iqr_outlier_count']}, "
            f"Z outliers={anom['statistical_baselines']['z_score_outlier_count']}"
        )
        print(
            f"  Net Billed Forecast: LR MAE={net_ev['linear_regression']['mae']} vs Base MAE={net_ev['historical_average_baseline']['mae']} | "
            f"LR RMSE={net_ev['linear_regression']['rmse']} vs Base RMSE={net_ev['historical_average_baseline']['rmse']}"
        )
        print(
            f"  Gross Usage Forecast: LR MAE={gross_ev['linear_regression']['mae']} vs Base MAE={gross_ev['historical_average_baseline']['mae']} | "
            f"LR RMSE={gross_ev['linear_regression']['rmse']} vs Base RMSE={gross_ev['historical_average_baseline']['rmse']} | "
            f"LR MAPE={gross_ev['linear_regression']['mape_pct']}%"
        )
        print(f"  Recommendations generated: {recs['recommendation_count']}")
