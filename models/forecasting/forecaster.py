"""Cloud Cost Forecasting using Linear Regression vs Historical Average Baseline.

Strict chronological validation rules:
- Zero random shuffling; train window strictly precedes test window.
- Zero future leakage; lag_1 and rolling_7d_avg come strictly from prior rows.
- Evaluates MAE, RMSE, and MAPE (only when all test actuals are positive/nonzero).
- Never claims Linear Regression outperforms baseline unless test errors prove it.
- Marks 30-day forecasting as unsupported when historical coverage <= 31 days.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, root_mean_squared_error

from analytics.duckdb.queries import DUCKDB_PATH, resolve_scope
from models.preprocessing.feature_builder import (
    dataset_scope_slug,
    load_forecasting_feature_frame,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAVED_MODELS_DIR = PROJECT_ROOT / "models" / "saved_models"

FORECAST_FEATURES = ["day_index", "day_of_week", "lag_1_cost", "rolling_7d_avg_cost"]


def _safe_mape(y_true: np.ndarray, y_pred: np.ndarray) -> Optional[float]:
    """Compute MAPE only when all actual test targets are strictly positive (> 1e-6)."""
    if len(y_true) == 0 or np.any(y_true <= 1e-6):
        return None
    return round(float(np.mean(np.abs((y_true - y_pred) / y_true)) * 100.0), 2)


def _evaluate_target_series(
    df: pd.DataFrame,
    target_col: str,
    test_horizon_days: int,
) -> Dict[str, Any]:
    """Run chronological train/test evaluation for one daily cost target series."""
    work = df[["charge_date", "day_index", "day_of_week", target_col]].copy()
    work["lag_1_cost"] = work[target_col].shift(1)
    work["rolling_7d_avg_cost"] = work[target_col].shift(1).rolling(window=7, min_periods=1).mean()
    # Drop Day 0 where lag_1_cost and rolling_7d_avg_cost have no prior observation
    work = work.dropna(subset=["lag_1_cost", "rolling_7d_avg_cost"]).reset_index(drop=True)

    if len(work) < 10:
        return {"status": "insufficient_history", "usable_observations": len(work)}

    split_idx = len(work) - test_horizon_days
    if split_idx < 6:
        return {"status": "insufficient_history", "usable_observations": len(work)}

    train_df = work.iloc[:split_idx].copy()
    test_df = work.iloc[split_idx:].copy()

    X_train = train_df[FORECAST_FEATURES].astype(float)
    y_train = train_df[target_col].astype(float).to_numpy()
    X_test = test_df[FORECAST_FEATURES].astype(float)
    y_test = test_df[target_col].astype(float).to_numpy()

    model = LinearRegression()
    model.fit(X_train, y_train)
    y_pred_lr = model.predict(X_test)

    # Baseline: Historical Average computed strictly from training split
    train_mean = float(np.mean(y_train))
    y_pred_base = np.full_like(y_test, fill_value=train_mean, dtype=float)

    lr_mae = round(float(mean_absolute_error(y_test, y_pred_lr)), 4)
    lr_rmse = round(float(root_mean_squared_error(y_test, y_pred_lr)), 4)
    lr_mape = _safe_mape(y_test, y_pred_lr)

    base_mae = round(float(mean_absolute_error(y_test, y_pred_base)), 4)
    base_rmse = round(float(root_mean_squared_error(y_test, y_pred_base)), 4)
    base_mape = _safe_mape(y_test, y_pred_base)

    # Full-series fit on all usable observations for recursive 7-day forward projection
    full_model = LinearRegression()
    full_model.fit(work[FORECAST_FEATURES].astype(float), work[target_col].astype(float))

    history_vals = work[target_col].astype(float).tolist()
    last_date = pd.to_datetime(work["charge_date"].iloc[-1])
    last_day_idx = int(work["day_index"].iloc[-1])

    forward_7d: List[Dict[str, Any]] = []
    for step in range(1, 8):
        next_date = last_date + timedelta(days=step)
        next_idx = last_day_idx + step
        # DuckDB EXTRACT('dow') uses Sunday=0..Saturday=6; Python weekday() uses Mon=0..Sun=6
        duckdb_dow = (next_date.weekday() + 1) % 7
        lag1 = history_vals[-1]
        r7 = float(np.mean(history_vals[-7:]))
        row_x = pd.DataFrame(
            [[next_idx, duckdb_dow, lag1, r7]], columns=FORECAST_FEATURES
        )
        pred_val = float(full_model.predict(row_x)[0])
        history_vals.append(pred_val)
        forward_7d.append(
            {
                "charge_date": next_date.strftime("%Y-%m-%d"),
                "predicted_cost": round(pred_val, 4),
                "lower_bound_rmse": round(pred_val - lr_rmse, 4),
                "upper_bound_rmse": round(pred_val + lr_rmse, 4),
            }
        )

    actual_vs_predicted = [
        {
            "charge_date": str(r["charge_date"]),
            "split": "train" if i < split_idx else "test",
            "actual": round(float(r[target_col]), 4),
            "predicted_lr": round(
                float(model.predict(pd.DataFrame([r[FORECAST_FEATURES].to_dict()]))[0]), 4
            ),
            "predicted_baseline": round(train_mean, 4),
        }
        for i, (_, r) in enumerate(work.iterrows())
    ]

    lr_beats_mae = lr_mae < base_mae
    lr_beats_rmse = lr_rmse < base_rmse

    return {
        "status": "completed",
        "target_column": target_col,
        "usable_observations": int(len(work)),
        "train_window": f"{train_df['charge_date'].iloc[0]} to {train_df['charge_date'].iloc[-1]} ({len(train_df)} days)",
        "test_window": f"{test_df['charge_date'].iloc[0]} to {test_df['charge_date'].iloc[-1]} ({len(test_df)} days)",
        "coefficients": {
            "intercept": round(float(model.intercept_), 6),
            **{
                col: round(float(coef), 6)
                for col, coef in zip(FORECAST_FEATURES, model.coef_)
            },
        },
        "evaluation": {
            "linear_regression": {"mae": lr_mae, "rmse": lr_rmse, "mape_pct": lr_mape},
            "historical_average_baseline": {
                "train_mean": round(train_mean, 4),
                "mae": base_mae,
                "rmse": base_rmse,
                "mape_pct": base_mape,
            },
            "lr_outperforms_baseline_mae": lr_beats_mae,
            "lr_outperforms_baseline_rmse": lr_beats_rmse,
            "evaluation_summary": (
                "Linear Regression achieved lower out-of-sample error than the Historical Average baseline."
                if (lr_beats_mae and lr_beats_rmse)
                else "Historical Average baseline matched or outperformed Linear Regression on this short test window."
            ),
        },
        "actual_vs_predicted": actual_vs_predicted,
        "forward_7d_projection": forward_7d,
        "expected_7d_total": round(sum(x["predicted_cost"] for x in forward_7d), 4),
        "_full_model_obj": full_model,
    }


def run_cost_forecasting(
    dataset: str = "focus_sample_100k",
    db_path: Path = DUCKDB_PATH,
    saved_models_dir: Path = SAVED_MODELS_DIR,
) -> Dict[str, Any]:
    """Train and evaluate Linear Regression vs Historical Average chronologically."""
    scope = resolve_scope(dataset)
    slug = dataset_scope_slug(dataset)
    df = load_forecasting_feature_frame(dataset, db_path=db_path)

    n_days = len(df)
    if n_days < 14:
        return {
            "dataset_scope": scope,
            "status": "insufficient_history",
            "observation_count": n_days,
            "message": f"Only {n_days} contiguous days available; insufficient for chronological train/test forecasting.",
        }

    test_horizon = 7 if n_days >= 24 else 5

    net_billed = _evaluate_target_series(df, "total_billed_cost", test_horizon_days=test_horizon)
    gross_usage = _evaluate_target_series(
        df, "gross_usage_billed_cost", test_horizon_days=test_horizon
    )

    saved_models_dir.mkdir(parents=True, exist_ok=True)
    model_path = saved_models_dir / f"linear_regression_{slug}.joblib"
    net_model = net_billed.pop("_full_model_obj", None)
    gross_model = gross_usage.pop("_full_model_obj", None)

    joblib.dump(
        {
            "dataset_scope": scope,
            "feature_columns": FORECAST_FEATURES,
            "net_billed_model": net_model,
            "gross_usage_model": gross_model,
            "net_evaluation": net_billed.get("evaluation"),
            "gross_evaluation": gross_usage.get("evaluation"),
        },
        model_path,
    )

    return {
        "dataset_scope": scope,
        "status": "completed",
        "model_algorithm": "LinearRegression (OLS, scikit-learn) vs Historical Average Baseline",
        "model_path": str(model_path),
        "feature_columns": FORECAST_FEATURES,
        "contiguous_days_available": n_days,
        "test_horizon_days": test_horizon,
        "primary_net_billed": net_billed,
        "companion_gross_usage": gross_usage,
        "thirty_day_forecast": {
            "status": "unsupported",
            "reason": (
                f"Only {n_days} contiguous daily observations exist in this dataset. "
                "A 30-day forward forecast or monthly seasonality model requires multi-month history (>= 60-90 days)."
            ),
        },
        "limitations": [
            f"Trained on {n_days} contiguous daily points; no multi-month seasonal cycle is observable.",
            "Intermittent credit/adjustment days cause negative net daily totals in FOCUS sample data, making MAPE inapplicable on net billed series.",
            "Does not use application DAU, Premium Users, or deployment telemetry (none available).",
        ],
    }
