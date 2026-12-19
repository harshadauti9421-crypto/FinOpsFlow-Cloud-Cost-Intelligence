"""Cloud Cost Anomaly Detection using Isolation Forest + statistical baselines.

Design principles:
- Simple, transparent, undergraduate-viva-explainable scikit-learn Pipeline
  (StandardScaler + IsolationForest with fixed random_state=42).
- Paired with 7-day rolling average, percentage cost change, Rolling Median/IQR,
  and Z-score comparison so every flagged day is explainable in plain English.
- Never labels an anomaly as fraud, a confirmed billing error, or financial loss.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from analytics.duckdb.queries import DUCKDB_PATH, resolve_scope
from models.preprocessing.feature_builder import (
    dataset_scope_slug,
    load_anomaly_feature_frame,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAVED_MODELS_DIR = PROJECT_ROOT / "models" / "saved_models"

ANOMALY_FEATURE_COLUMNS = [
    "total_billed_cost",
    "gross_usage_billed_cost",
    "credits_and_adjustments_billed_cost",
    "rolling_7d_avg_billed_cost",
    "pct_change_vs_prev_day",
    "distinct_resources",
    "distinct_services",
]


def _build_suggested_investigation(row: pd.Series) -> List[str]:
    """Provide actionable, non-speculative FinOps investigation steps for an unusual day."""
    cost = float(row["total_billed_cost"])
    svc = row.get("top_service") or "the top contributing service"
    prov = row.get("top_provider") or "the cloud provider"
    res = row.get("top_resource_id") or "account-level charges"
    dt = row["charge_date"]
    if cost < 0:
        return [
            f"Inspect Credit and Adjustment line items for {svc} ({prov}) on {dt}.",
            "Verify whether billing credits, commitment true-ups, or usage re-rating offset gross usage.",
            "Confirm net credit posting matches expected billing cycle invoice adjustments.",
        ]
    return [
        f"Filter Cost Explorer to {dt} and inspect {svc} ({prov}) SKU quantities and pricing tiers.",
        f"Check resource '{res}' (${float(row.get('top_resource_billed_cost') or 0):.2f}) for scaling or configuration changes.",
        "Verify whether the spike correlates with planned batch workloads or requires budget alert tuning.",
    ]


def _build_explanation(row: pd.Series, iqr_flag: bool, z_score: float, hist_avg: float) -> str:
    """Create a plain-English, non-alarmist explanation for each daily observation."""
    cost = float(row["total_billed_cost"])
    r7 = row["rolling_7d_avg_billed_cost"]
    pct = row["pct_change_vs_prev_day"]
    top_svc = row.get("top_service") or "N/A"
    top_prov = row.get("top_provider") or "N/A"

    parts: List[str] = []
    if cost < 0:
        parts.append(
            f"Net daily billed cost (${cost:.2f}) was negative due to credits/adjustments "
            f"exceeding gross usage (${float(row['gross_usage_billed_cost']):.2f})."
        )
    elif pd.notna(r7) and abs(float(r7)) > 1e-6 and cost > float(r7) * 1.4:
        parts.append(
            f"Daily spend (${cost:.2f}) was significantly above the prior 7-day rolling average (${float(r7):.2f})."
        )
    elif pd.notna(r7) and abs(float(r7)) > 1e-6 and cost < float(r7) * 0.65:
        parts.append(
            f"Daily spend (${cost:.2f}) dropped notably below the prior 7-day rolling average (${float(r7):.2f})."
        )
    else:
        parts.append(
            f"Daily spend (${cost:.2f}) vs historical mean (${hist_avg:.2f}) showed multivariate deviation across cost/resource counts."
        )

    if pd.notna(pct):
        parts.append(f"Day-over-day change: {float(pct):+.1f}%.")
    if iqr_flag:
        parts.append("Also outside 1.5x IQR statistical bounds.")
    if abs(z_score) >= 2.0:
        parts.append(f"Z-score = {z_score:+.2f}.")
    parts.append(
        f"Largest magnitude contributor: {top_prov} / {top_svc} (${float(row.get('top_service_billed_cost') or 0):.2f})."
    )
    parts.append("Note: Unusual spending indicates statistical deviation, not confirmed fraud or error.")
    return " ".join(parts)


def run_anomaly_detection(
    dataset: str = "focus_sample_100k",
    contamination: float = 0.13,
    db_path: Path = DUCKDB_PATH,
    saved_models_dir: Path = SAVED_MODELS_DIR,
) -> Dict[str, Any]:
    """Train Isolation Forest on contiguous daily features and compare with statistical baselines."""
    scope = resolve_scope(dataset)
    slug = dataset_scope_slug(dataset)
    df = load_anomaly_feature_frame(dataset, db_path=db_path)

    if len(df) < 10:
        return {
            "dataset_scope": scope,
            "status": "insufficient_history",
            "observation_count": len(df),
            "message": "Fewer than 10 contiguous daily observations available; Isolation Forest skipped.",
            "records": [],
        }

    # Prepare causal feature matrix (fill Day-0 missing lag/rolling strictly with Day-0 observed cost / 0% change)
    feat_df = df.copy()
    feat_df["rolling_7d_avg_billed_cost"] = feat_df["rolling_7d_avg_billed_cost"].fillna(
        feat_df["total_billed_cost"]
    )
    feat_df["pct_change_vs_prev_day"] = feat_df["pct_change_vs_prev_day"].fillna(0.0)
    X = feat_df[ANOMALY_FEATURE_COLUMNS].astype(float)

    pipeline = Pipeline(
        [
            ("scaler", StandardScaler()),
            (
                "isolation_forest",
                IsolationForest(
                    n_estimators=200,
                    contamination=contamination,
                    random_state=42,
                ),
            ),
        ]
    )
    pipeline.fit(X)
    preds = pipeline.predict(X)  # -1 = anomaly, 1 = normal
    decision_scores = pipeline.decision_function(X)  # lower = more anomalous

    # Statistical baselines for comparison
    series = feat_df["total_billed_cost"].astype(float)
    hist_avg = float(series.mean())
    hist_std = float(series.std(ddof=1)) if len(series) > 1 else 0.0
    q1 = float(series.quantile(0.25))
    median_val = float(series.median())
    q3 = float(series.quantile(0.75))
    iqr = q3 - q1
    iqr_low = q1 - 1.5 * iqr
    iqr_high = q3 + 1.5 * iqr

    saved_models_dir.mkdir(parents=True, exist_ok=True)
    model_path = saved_models_dir / f"isolation_forest_{slug}.joblib"
    joblib.dump(
        {
            "pipeline": pipeline,
            "feature_columns": ANOMALY_FEATURE_COLUMNS,
            "dataset_scope": scope,
            "historical_avg": hist_avg,
            "iqr_bounds": (iqr_low, iqr_high),
        },
        model_path,
    )

    records: List[Dict[str, Any]] = []
    for idx, row in feat_df.iterrows():
        cost = float(row["total_billed_cost"])
        z_val = (cost - hist_avg) / hist_std if hist_std > 1e-9 else 0.0
        iqr_flag = bool(cost < iqr_low or cost > iqr_high)
        z_flag = bool(abs(z_val) >= 2.0)
        is_anomaly = bool(preds[idx] == -1)
        classification = "Unusual Spending" if is_anomaly else "Normal Spending"
        raw_score = float(decision_scores[idx])
        # Higher normalized severity in [0, 1] indicates stronger anomaly
        anomaly_severity = round(float(max(0.0, min(1.0, 0.5 - raw_score))), 4)

        explanation = (
            _build_explanation(row, iqr_flag, z_val, hist_avg)
            if is_anomaly or iqr_flag or z_flag
            else "Daily expenditure aligns with recent 7-day and historical spending patterns."
        )

        expected_baseline = (
            round(float(df.loc[idx, "rolling_7d_avg_billed_cost"]), 4)
            if pd.notna(df.loc[idx, "rolling_7d_avg_billed_cost"])
            else round(hist_avg, 4)
        )
        methods = ["IsolationForest"]
        if iqr_flag:
            methods.append("Statistical_IQR")
        if z_flag:
            methods.append("Statistical_ZScore")

        records.append(
            {
                "charge_date": row["charge_date"],
                "classification": classification,
                "is_anomaly": is_anomaly,
                "decision_score": round(raw_score, 4),
                "anomaly_score": anomaly_severity,
                "anomaly_severity": anomaly_severity,
                "detection_method": " + ".join(methods),
                "actual_expenditure": round(cost, 4),
                "gross_usage_expenditure": round(float(row["gross_usage_billed_cost"]), 4),
                "expected_baseline": expected_baseline,
                "historical_average": round(hist_avg, 4),
                "rolling_7d_average": (
                    round(float(df.loc[idx, "rolling_7d_avg_billed_cost"]), 4)
                    if pd.notna(df.loc[idx, "rolling_7d_avg_billed_cost"])
                    else None
                ),
                "pct_cost_change": (
                    round(float(df.loc[idx, "pct_change_vs_prev_day"]), 2)
                    if pd.notna(df.loc[idx, "pct_change_vs_prev_day"])
                    else None
                ),
                "z_score": round(float(z_val), 3),
                "iqr_outlier": iqr_flag,
                "z_score_outlier": z_flag,
                "affected_provider": row.get("top_provider"),
                "affected_service": row.get("top_service"),
                "affected_service_category": row.get("top_service_category"),
                "affected_resource": row.get("top_resource_id") if pd.notna(row.get("top_resource_id")) else None,
                "affected_resource_cost": (
                    float(row.get("top_resource_billed_cost"))
                    if pd.notna(row.get("top_resource_billed_cost"))
                    else None
                ),
                "distinct_resources": int(row["distinct_resources"]),
                "distinct_services": int(row["distinct_services"]),
                "explanation": explanation,
                "suggested_investigation": (
                    _build_suggested_investigation(row)
                    if is_anomaly or iqr_flag or z_flag
                    else ["No investigation required; spending falls within baseline range."]
                ),
            }
        )

    unusual_records = [r for r in records if r["is_anomaly"]]
    return {
        "dataset_scope": scope,
        "status": "completed",
        "model_algorithm": "IsolationForest (scikit-learn) + StandardScaler",
        "model_path": str(model_path),
        "feature_columns": ANOMALY_FEATURE_COLUMNS,
        "observation_count": len(records),
        "anomaly_count": len(unusual_records),
        "statistical_baselines": {
            "historical_mean": round(hist_avg, 4),
            "historical_std": round(hist_std, 4),
            "median": round(median_val, 4),
            "q1": round(q1, 4),
            "q3": round(q3, 4),
            "iqr": round(iqr, 4),
            "iqr_lower_bound": round(iqr_low, 4),
            "iqr_upper_bound": round(iqr_high, 4),
            "iqr_outlier_count": sum(1 for r in records if r["iqr_outlier"]),
            "z_score_outlier_count": sum(1 for r in records if r["z_score_outlier"]),
        },
        "limitations": [
            f"Evaluated on {len(records)} contiguous daily observations; short history limits long-term seasonal baseline calibration.",
            "No deployment event logs exist in the secondary dataset; anomalies cannot be attributed to code deployments.",
        ],
        "records": records,
    }


def detect_service_level_anomalies(
    dataset: str = "focus_sample_100k",
    z_threshold: float = 2.0,
    min_mean_cost: float = 0.5,
    db_path: Path = DUCKDB_PATH,
) -> List[Dict[str, Any]]:
    """Identify unusual service-day cost spikes via Z-score and percentage over service baseline."""
    import duckdb

    scope = resolve_scope(dataset)
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        df = con.execute(
            """
            SELECT
                charge_date::VARCHAR AS charge_date,
                provider_name,
                service_name,
                ROUND(SUM(billed_cost), 4) AS observed_cost
            FROM mart_cloud_spend
            WHERE dataset_scope = ?
            GROUP BY 1, 2, 3
            ORDER BY 2, 3, 1
            """,
            [scope],
        ).df()
    finally:
        con.close()

    if df.empty:
        return []

    findings: List[Dict[str, Any]] = []
    for (prov, svc), grp in df.groupby(["provider_name", "service_name"]):
        if len(grp) < 5:
            continue
        vals = grp["observed_cost"].astype(float)
        mean_val = float(vals.mean())
        std_val = float(vals.std(ddof=0))
        if abs(mean_val) < min_mean_cost or std_val <= 1e-6:
            continue
        for _, r in grp.iterrows():
            obs = float(r["observed_cost"])
            z = (obs - mean_val) / std_val
            if abs(z) >= z_threshold:
                pct = ((obs - mean_val) / abs(mean_val)) * 100.0
                findings.append(
                    {
                        "charge_date": r["charge_date"],
                        "provider_name": prov,
                        "service_name": svc,
                        "observed_cost": round(obs, 4),
                        "baseline_mean_cost": round(mean_val, 4),
                        "pct_change_vs_baseline": round(pct, 2),
                        "z_score": round(z, 2),
                        "priority": "High" if abs(z) >= 3.0 else "Medium",
                        "status": "Unusual Service Spend (Requires Investigation)",
                        "suggestion": (
                            f"Inspect {svc} ({prov}) usage quantities and SKUs on {r['charge_date']}; "
                            f"observed spend deviated {pct:+.1f}% from service baseline."
                        ),
                    }
                )
    findings.sort(key=lambda x: abs(x["z_score"]), reverse=True)
    return findings


def detect_resource_level_anomalies(
    dataset: str = "focus_sample_100k",
    z_threshold: float = 2.0,
    min_mean_cost: float = 0.05,
    top_resources_limit: int = 200,
    db_path: Path = DUCKDB_PATH,
) -> List[Dict[str, Any]]:
    """Detect resource-level daily cost spikes among top attributed resources."""
    import duckdb

    scope = resolve_scope(dataset)
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        df = con.execute(
            """
            WITH top_res AS (
                SELECT resource_id
                FROM mart_resource_spend
                WHERE dataset_scope = ?
                  AND has_resource_id = TRUE
                ORDER BY ABS(billed_cost) DESC
                LIMIT ?
            )
            SELECT
                f.charge_date::VARCHAR AS charge_date,
                f.provider_name,
                f.service_name,
                f.resource_id,
                ROUND(SUM(f.billed_cost), 4) AS observed_cost
            FROM fact_cloud_cost f
            JOIN top_res t ON f.resource_id = t.resource_id
            WHERE f.dataset_scope = ?
              AND f.has_resource_id = TRUE
            GROUP BY 1, 2, 3, 4
            ORDER BY 4, 1
            """,
            [scope, top_resources_limit, scope],
        ).df()
    finally:
        con.close()

    if df.empty:
        return []

    findings: List[Dict[str, Any]] = []
    for (prov, svc, res_id), grp in df.groupby(["provider_name", "service_name", "resource_id"]):
        if len(grp) < 5:
            continue
        vals = grp["observed_cost"].astype(float)
        mean_val = float(vals.mean())
        std_val = float(vals.std(ddof=0))
        if abs(mean_val) < min_mean_cost or std_val <= 1e-6:
            continue
        for _, r in grp.iterrows():
            obs = float(r["observed_cost"])
            z = (obs - mean_val) / std_val
            if abs(z) >= z_threshold:
                pct = ((obs - mean_val) / abs(mean_val)) * 100.0
                findings.append(
                    {
                        "charge_date": r["charge_date"],
                        "provider_name": prov,
                        "service_name": svc,
                        "resource_id": res_id,
                        "observed_cost": round(obs, 4),
                        "expected_baseline": round(mean_val, 4),
                        "pct_change_vs_baseline": round(pct, 2),
                        "anomaly_score": round(abs(z), 3),
                        "z_score": round(z, 2),
                        "detection_method": "Statistical_ZScore_Resource",
                        "priority": "High" if abs(z) >= 3.0 else "Medium",
                        "status": "Unusual Resource Spend (Requires Investigation)",
                        "suggestion": (
                            f"Inspect resource '{res_id}' ({svc}, {prov}) on {r['charge_date']}; "
                            f"spend deviated {pct:+.1f}% from resource mean (${mean_val:.4f})."
                        ),
                    }
                )
    findings.sort(key=lambda x: abs(x["z_score"]), reverse=True)
    return findings


def detect_provider_level_anomalies(
    dataset: str = "focus_sample_100k",
    z_threshold: float = 1.8,
    db_path: Path = DUCKDB_PATH,
) -> List[Dict[str, Any]]:
    """Detect provider-level daily expenditure deviations."""
    import duckdb

    scope = resolve_scope(dataset)
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        df = con.execute(
            """
            SELECT
                charge_date::VARCHAR AS charge_date,
                provider_name,
                ROUND(SUM(billed_cost), 4) AS observed_cost
            FROM mart_cloud_spend
            WHERE dataset_scope = ?
            GROUP BY 1, 2
            ORDER BY 2, 1
            """,
            [scope],
        ).df()
    finally:
        con.close()

    if df.empty:
        return []

    findings: List[Dict[str, Any]] = []
    for prov, grp in df.groupby("provider_name"):
        if len(grp) < 5:
            continue
        vals = grp["observed_cost"].astype(float)
        mean_val = float(vals.mean())
        std_val = float(vals.std(ddof=0))
        if std_val <= 1e-6:
            continue
        for _, r in grp.iterrows():
            obs = float(r["observed_cost"])
            z = (obs - mean_val) / std_val
            if abs(z) >= z_threshold:
                pct = ((obs - mean_val) / abs(mean_val)) * 100.0 if abs(mean_val) > 1e-6 else 0.0
                findings.append(
                    {
                        "charge_date": r["charge_date"],
                        "provider_name": prov,
                        "observed_cost": round(obs, 4),
                        "expected_baseline": round(mean_val, 4),
                        "pct_change_vs_baseline": round(pct, 2),
                        "anomaly_score": round(abs(z), 3),
                        "z_score": round(z, 2),
                        "detection_method": "Statistical_ZScore_Provider",
                        "priority": "High" if abs(z) >= 2.5 else "Medium",
                        "status": "Unusual Provider Spend (Requires Investigation)",
                        "suggestion": f"Review {prov} daily billing breakdown on {r['charge_date']} ({pct:+.1f}% vs provider mean).",
                    }
                )
    findings.sort(key=lambda x: abs(x["z_score"]), reverse=True)
    return findings

