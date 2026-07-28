import logging
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import os

from sklearn.metrics import (
    r2_score,
    mean_squared_error,
    mean_absolute_percentage_error,
    mean_absolute_error
)

log = logging.getLogger(__name__)


# ==========================
# ALL ACCURACY METRICS
# ==========================

def compute_accuracy_metrics(actual, predicted):
    """
    Computes 6 accuracy metrics between actual and predicted arrays.

    MAE   - Mean Absolute Error
            Average absolute difference in units. Easy to explain to clients.
            "On average the forecast was off by X units."

    RMSE  - Root Mean Squared Error
            Penalises large errors more heavily than MAE.
            Good for catching occasional big misses.

    MAPE  - Mean Absolute Percentage Error
            Average % error. Scale-independent, works across products.
            "On average the forecast was X% off."

    SMAPE - Symmetric MAPE
            Fixes MAPE's bias when actual values are near zero.
            More reliable than MAPE for low-volume products.

    R2    - Coefficient of Determination
            1.0 = perfect. 0.0 = no better than predicting the mean.
            Negative = worse than the mean.

    WAPE  - Weighted Absolute Percentage Error
            Total absolute error / total actual demand.
            Best single metric for supply chain / inventory decisions.
    """

    actual    = np.array(actual,    dtype=float)
    predicted = np.array(predicted, dtype=float)

    # Avoid division by zero
    mask    = actual != 0
    a_safe  = actual[mask]
    p_safe  = predicted[mask]

    mae   = mean_absolute_error(actual, predicted)
    rmse  = float(np.sqrt(mean_squared_error(actual, predicted)))
    mape  = float(mean_absolute_percentage_error(a_safe, p_safe) * 100) if len(a_safe) > 0 else 0.0
    smape = float(np.mean(
        2 * np.abs(a_safe - p_safe) /
        (np.abs(a_safe) + np.abs(p_safe))
    ) * 100) if len(a_safe) > 0 else 0.0
    r2    = float(r2_score(actual, predicted))
    wape  = float(
        np.sum(np.abs(actual - predicted)) /
        np.sum(np.abs(actual)) * 100
    ) if np.sum(np.abs(actual)) > 0 else 0.0

    return {
        "MAE":   round(mae,   2),
        "RMSE":  round(rmse,  2),
        "MAPE_%":  round(mape,  2),
        "SMAPE_%": round(smape, 2),
        "R2":    round(r2,    4),
        "WAPE_%":  round(wape,  2),
    }


# ==========================
# ACCURACY GRADE
# ==========================

def get_accuracy_grade(mape, wape=None):
    """
    Uses WAPE as primary grade if provided — more reliable
    for low-volume products where MAPE can be misleadingly high.
    Falls back to MAPE if WAPE not available.
    """

    # Use WAPE if available (more reliable for low-volume)
    score = wape if (wape is not None and wape > 0) else mape

    if score < 5:
        return "A+", "Excellent"
    elif score < 10:
        return "A",  "Very Good"
    elif score < 15:
        return "B",  "Good"
    elif score < 20:
        return "C",  "Acceptable"
    elif score < 35:
        return "D",  "Poor — consider more data"
    else:
        return "F",  "Unreliable — insufficient data or high volatility"

# ==========================
# BACKTEST (HOLDOUT)
# ==========================

def run_backtest(
    series,
    feat_df,
    ensemble,
    lower_model,
    upper_model,
    horizon=7
):
    """
    Holdout backtest: hide the last `horizon` days of real data,
    forecast them using the trained model, then compare vs actual.

    This gives TRUE out-of-sample accuracy — not training accuracy.

    Steps:
      1. Split: train on all except last horizon rows
      2. Use last row of train as starting point
      3. Walk-forward forecast horizon steps
      4. Compare predictions vs actual held-out values
      5. Return all 6 accuracy metrics on real future data

    Returns dict of metrics + actual + predicted arrays.
    """

    from forecasting import _update_row, _ensemble_predict

    if len(feat_df) <= horizon + 10:
        log.warning(
            f"Not enough data for backtest "
            f"(need > {horizon + 10} rows, got {len(feat_df)}). Skipping."
        )
        return None

    # Split
    train_feat  = feat_df.iloc[:-horizon].copy()
    actual_vals = feat_df['y'].iloc[-horizon:].values
    history     = list(series.values[:-horizon])

    last_row = train_feat.iloc[-1:].copy()
    preds    = []

    for step in range(horizon):

        input_row = last_row.drop(columns=['y'])
        pred      = _ensemble_predict(ensemble, input_row)
        preds.append(pred)

        new_row  = last_row.copy()
        new_row  = _update_row(new_row, pred, step, history)
        history.append(pred)
        last_row = new_row

    metrics = compute_accuracy_metrics(actual_vals, preds)

    grade, label = get_accuracy_grade(
        metrics['MAPE_%'],
        metrics['WAPE_%']
    )

    metrics['Grade']       = grade
    metrics['Grade_Label'] = label
    metrics['Actual']      = list(np.round(actual_vals, 2))
    metrics['Predicted']   = list(np.round(preds, 2))

    log.info(
        f"Backtest → MAPE: {metrics['MAPE_%']}%  "
        f"RMSE: {metrics['RMSE']}  "
        f"R2: {metrics['R2']}  "
        f"Grade: {grade} ({label})"
    )

    return metrics


# ==========================
# ROLLING WINDOW ACCURACY
# ==========================

def run_rolling_accuracy(
    series,
    feat_df,
    ensemble,
    n_windows=4,
    horizon=7
):
    """
    Runs the backtest across n_windows different time windows
    to check if accuracy is consistent or degrades over time.

    For each window:
      - Cuts data at a different historical point
      - Forecasts the next horizon days
      - Measures accuracy

    Returns a list of per-window metric dicts.
    Useful for detecting model drift — if accuracy gets worse
    in more recent windows, the model may need retraining.
    """

    from forecasting import _update_row, _ensemble_predict

    min_required = horizon * (n_windows + 1) + 10
    if len(feat_df) < min_required:
        log.warning(
            f"Not enough data for rolling accuracy "
            f"(need {min_required} rows). Skipping."
        )
        return []

    windows = []

    for w in range(n_windows, 0, -1):

        end_idx   = len(feat_df) - (w - 1) * horizon
        start_idx = max(0, end_idx - 60)

        window_feat   = feat_df.iloc[start_idx:end_idx].copy()
        train_feat    = window_feat.iloc[:-horizon].copy()
        actual_vals   = window_feat['y'].iloc[-horizon:].values
        history       = list(series.values[start_idx:end_idx - horizon])

        if len(train_feat) < 10:
            continue

        last_row = train_feat.iloc[-1:].copy()
        preds    = []

        for step in range(horizon):

            input_row = last_row.drop(columns=['y'])
            pred      = _ensemble_predict(ensemble, input_row)
            preds.append(pred)

            new_row  = last_row.copy()
            new_row  = _update_row(new_row, pred, step, history)
            history.append(pred)
            last_row = new_row

        metrics          = compute_accuracy_metrics(actual_vals, preds)
        grade, label = get_accuracy_grade(
        metrics['MAPE_%'],
        metrics['WAPE_%']
    )
        metrics['Grade'] = grade
        metrics['Window'] = f"W{n_windows - w + 1}"
        windows.append(metrics)

    return windows


# ==========================
# ACCURACY CHART
# ==========================

def plot_accuracy_chart(
    product,
    actual,
    predicted,
    lower=None,
    upper=None,
    output_folder="."
):
    """
    Plots actual vs predicted for the backtest horizon.
    Shows prediction interval band if lower/upper provided.
    Saves PNG to output_folder.
    """

    fig, ax = plt.subplots(figsize=(10, 4))

    days = list(range(1, len(actual) + 1))

    ax.plot(
        days, actual,
        label="Actual",
        color="#2196F3",
        linewidth=2,
        marker="o",
        markersize=5
    )

    ax.plot(
        days, predicted,
        label="Predicted",
        color="#FF5722",
        linewidth=2,
        linestyle="--",
        marker="s",
        markersize=5
    )

    if lower is not None and upper is not None:
        ax.fill_between(
            days, lower, upper,
            alpha=0.15,
            color="#FF5722",
            label="Prediction band (P10–P90)"
        )

    # Error bars
    for i, (a, p) in enumerate(zip(actual, predicted)):
        ax.plot(
            [days[i], days[i]], [a, p],
            color="grey",
            linewidth=0.8,
            linestyle=":"
        )

    ax.set_title(
        f"{product} — Backtest: Actual vs Predicted",
        fontsize=12, fontweight='bold'
    )
    ax.set_xlabel("Forecast Day")
    ax.set_ylabel("Sales")
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)

    plt.tight_layout()

    path = os.path.join(output_folder, f"{product}_accuracy.png")
    plt.savefig(path, dpi=120)
    plt.close()

    log.info(f"Accuracy chart saved: {path}")

    return path


# ==========================
# ROLLING ACCURACY CHART
# ==========================

def plot_rolling_accuracy(product, windows, output_folder="."):
    """
    Plots MAPE across rolling windows to show
    if the model is stable or drifting over time.
    """

    if not windows:
        return None

    labels = [w['Window'] for w in windows]
    mapes  = [w['MAPE_%'] for w in windows]
    r2s    = [w['R2'] for w in windows]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))

    # MAPE trend
    ax1.plot(labels, mapes, color="#FF5722", marker="o", linewidth=2)
    ax1.axhline(y=10, color="green",  linestyle=":", alpha=0.6, label="Good (10%)")
    ax1.axhline(y=20, color="orange", linestyle=":", alpha=0.6, label="Acceptable (20%)")
    ax1.set_title(f"{product} — MAPE across windows", fontsize=11)
    ax1.set_ylabel("MAPE %")
    ax1.legend(fontsize=8)
    ax1.grid(True, alpha=0.3)

    # R2 trend
    ax2.plot(labels, r2s, color="#2196F3", marker="s", linewidth=2)
    ax2.axhline(y=0.7, color="green",  linestyle=":", alpha=0.6, label="Good (0.7)")
    ax2.axhline(y=0.5, color="orange", linestyle=":", alpha=0.6, label="Acceptable (0.5)")
    ax2.set_title(f"{product} — R2 across windows", fontsize=11)
    ax2.set_ylabel("R2 Score")
    ax2.legend(fontsize=8)
    ax2.grid(True, alpha=0.3)

    plt.suptitle(f"{product} — Model Stability Check", fontsize=12, fontweight='bold')
    plt.tight_layout()

    path = os.path.join(output_folder, f"{product}_rolling_accuracy.png")
    plt.savefig(path, dpi=120)
    plt.close()

    log.info(f"Rolling accuracy chart saved: {path}")

    return path