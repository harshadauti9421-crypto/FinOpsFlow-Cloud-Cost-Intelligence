"""Phase 6 Pytest suite: Isolation Forest, Linear Regression, and FinOps recommendations."""

from __future__ import annotations

from pathlib import Path

from models.anomaly_detection.detector import run_anomaly_detection
from models.forecasting.forecaster import run_cost_forecasting
from recommendations.engine import generate_recommendations


def test_isolation_forest_anomaly_detection_and_joblib(tmp_path: Path) -> None:
    """Verify Isolation Forest runs cleanly, saves Joblib artifact, and explains anomalies."""
    res = run_anomaly_detection("focus_sample_100k", saved_models_dir=tmp_path)
    assert res["status"] == "completed"
    assert res["observation_count"] == 30
    assert res["anomaly_count"] >= 1
    assert Path(res["model_path"]).exists()

    for rec in res["records"]:
        assert rec["classification"] in {"Normal Spending", "Unusual Spending"}
        assert isinstance(rec["explanation"], str) and len(rec["explanation"]) > 10


def test_linear_regression_chronological_split_and_mape_guard(tmp_path: Path) -> None:
    """Verify strict chronological split (train < test), MAPE null-guard, and 30d limit."""
    res = run_cost_forecasting("focus_sample_100k", saved_models_dir=tmp_path)
    assert res["status"] == "completed"
    assert Path(res["model_path"]).exists()
    assert res["thirty_day_forecast"]["status"] == "unsupported"

    net = res["primary_net_billed"]
    avp = net["actual_vs_predicted"]
    train_dates = [r["charge_date"] for r in avp if r["split"] == "train"]
    test_dates = [r["charge_date"] for r in avp if r["split"] == "test"]
    assert max(train_dates) < min(test_dates)
    assert len(test_dates) == 7

    # Net billed test window contains negative credit day (2024-09-30 = -41.61) -> MAPE must be None
    assert net["evaluation"]["linear_regression"]["mape_pct"] is None
    assert net["evaluation"]["linear_regression"]["mae"] >= 0
    assert net["evaluation"]["linear_regression"]["rmse"] >= 0

    # Gross usage is strictly positive -> MAPE is computable
    gross = res["companion_gross_usage"]
    assert gross["evaluation"]["linear_regression"]["mape_pct"] is not None
    assert len(net["forward_7d_projection"]) == 7


def test_recommendations_never_fabricate_savings_or_utilization(tmp_path: Path) -> None:
    """Rule-based recommendations must cite real spend and avoid inventing utilization savings."""
    anom = run_anomaly_detection("focus_sample_100k", saved_models_dir=tmp_path)
    recs = generate_recommendations("focus_sample_100k", anomaly_result=anom)

    assert recs["recommendation_count"] >= 3
    assert len(recs["unavailable_rule_categories"]) >= 1
    for item in recs["recommendations"]:
        assert item["estimated_savings"] is None
        assert item["current_expenditure"] != 0
        assert item["calculation_methodology"]
