import logging
import numpy as np
import pandas as pd

from feature_engineering import stable_product_id

log = logging.getLogger(__name__)


# ==========================
# RECURSIVE FEATURE UPDATE
# ==========================

def _update_row(new_row, pred, step, history):
    """
    Red fix 1: Properly updates ALL features after each forecast step.
    history = list of all past + predicted values so far.
    """

    history = list(history) + [pred]

    # Fixed lags
    for lag in [1, 2, 7, 14, 30]:
        col = f'lag{lag}'
        if col in new_row.columns:
            new_row[col] = history[-lag] if len(history) >= lag else history[0]

    # Auto-selected lags
    for col in new_row.columns:
        if col.startswith('auto_lag'):
            lag = int(col.replace('auto_lag', ''))
            new_row[col] = history[-lag] if len(history) >= lag else history[0]

    # Rolling mean + std (window=7)
    window = history[-7:] if len(history) >= 7 else history
    new_row['rolling_mean'] = np.mean(window)

    if 'rolling_std' in new_row.columns:
        new_row['rolling_std'] = np.std(window) if len(window) > 1 else 0

    # EWMA
    if 'ewma' in new_row.columns:
        alpha = 2 / (7 + 1)
        prev_ewma = float(new_row['ewma'].values[0])
        new_row['ewma'] = alpha * pred + (1 - alpha) * prev_ewma

    # Day counter
    new_row['day'] = float(new_row['day'].values[0]) + 1

    # Fourier terms
    day = float(new_row['day'].values[0])
    for period in [7, 30, 365]:
        if f'sin_{period}' in new_row.columns:
            new_row[f'sin_{period}'] = np.sin(2 * np.pi * day / period)
        if f'cos_{period}' in new_row.columns:
            new_row[f'cos_{period}'] = np.cos(2 * np.pi * day / period)

    # Dominant period Fourier
    if 'sin_dom' in new_row.columns:
        prev_day = day - 1
        if prev_day != 0:
            ratio = day / prev_day
            new_row['sin_dom'] = float(new_row['sin_dom'].values[0]) * ratio
            new_row['cos_dom'] = float(new_row['cos_dom'].values[0]) * ratio

    # days_since_start
    if 'days_since_start' in new_row.columns:
        new_row['days_since_start'] = float(
            new_row['days_since_start'].values[0]
        ) + 1

    return new_row


# ==========================
# ENSEMBLE PREDICT
# ==========================

def _ensemble_predict(ensemble, input_row):
    """
    Run all 3 models and return weighted blended prediction.

    ACCURACY FIX: clipped to >= 0. Demand/sales can never be negative,
    but nothing stopped the boosting models from extrapolating below
    zero for slow-moving, declining, or intermittent-demand products —
    which then silently corrupted Revenue/Profit/Growth_% downstream
    (e.g. negative predicted demand made "Growth_%" swing wildly and
    could even flip Decision/Risk labels). This is used both for live
    forecasting and for accuracy.py's backtests, so backtest metrics
    also benefit from predictions staying in the physically valid range.
    """

    xgb_pred = ensemble['xgb']['model'].predict(input_row)[0]
    lgb_pred = ensemble['lgb']['model'].predict(input_row)[0]
    cat_pred = ensemble['cat']['model'].predict(input_row)[0]

    blended = (
        ensemble['xgb']['weight'] * xgb_pred +
        ensemble['lgb']['weight'] * lgb_pred +
        ensemble['cat']['weight'] * cat_pred
    )

    return max(blended, 0.0)


# ==========================
# MAIN FORECAST FUNCTION
# ==========================

def generate_forecast(
    ensemble,
    lower_model,
    upper_model,
    feat_df,
    series,
    confidence,
    global_model=None,
    global_features=None,
    product="",
    horizon=7
):
    """
    Walk-forward forecast with:
    - Proper recursive feature update (red fix 1)
    - 3-model ensemble prediction
    - Quantile bounds (lower/upper)
    - Optional global model blending
    Returns (future_avg, prediction_lower, prediction_upper,
             uncertainty, future_preds_list)
    """

    last_row = feat_df.iloc[-1:].copy()
    history  = list(series.values)

    future_preds = []
    lower_preds  = []
    upper_preds  = []

    for step in range(horizon):

        input_row = last_row.drop(columns=['y'])

        pred       = _ensemble_predict(ensemble, input_row)  # already clipped >= 0
        lower_pred = max(lower_model.predict(input_row)[0], 0.0)
        upper_pred = max(upper_model.predict(input_row)[0], 0.0)

        future_preds.append(pred)
        lower_preds.append(lower_pred)
        upper_preds.append(upper_pred)

        new_row  = last_row.copy()
        new_row  = _update_row(new_row, pred, step, history)
        history.append(pred)
        last_row = new_row

    prediction_lower = np.mean(lower_preds)
    prediction_upper = np.mean(upper_preds)
    uncertainty      = prediction_upper - prediction_lower

    # ==========================
    # GLOBAL MODEL FORECAST
    # ==========================
    global_future_preds = []

    if global_model is not None:

        global_row     = feat_df.iloc[-1:].copy()
        global_history = list(series.values)
        global_row['product_id'] = stable_product_id(product)

        for step in range(horizon):

            row_for_global = global_row.copy()

            for col in global_features:
                if col not in row_for_global.columns:
                    row_for_global[col] = 0

            row_for_global = row_for_global[global_features]

            g_pred = max(global_model.predict(row_for_global)[0], 0.0)
            global_future_preds.append(g_pred)

            new_global_row = global_row.copy()
            new_global_row = _update_row(
                new_global_row, g_pred, step, global_history
            )
            new_global_row['product_id'] = stable_product_id(product)
            global_history.append(g_pred)
            global_row = new_global_row

    # ==========================
    # BLEND LOCAL + GLOBAL
    # ==========================
    local_avg = np.mean(future_preds)

    if len(global_future_preds) > 0:

        global_avg = np.mean(global_future_preds)

        # ACCURACY FIX: continuous blend weight instead of a hard cutoff.
        #
        # The old rule ("if len(series) < 30 or confidence < 0.5: use
        # 100% global, else use 70% local / 30% global") meant two
        # products differing by a hair — e.g. confidence 0.49 vs 0.51, or
        # 29 vs 30 days of history — could get completely different
        # forecast blends despite being nearly identical. That's a
        # discontinuity with no basis in the underlying data: confidence
        # 0.51 isn't meaningfully more trustworthy than 0.49.
        #
        # data_factor and confidence_factor each ramp linearly from 0->1
        # over a window around the old thresholds (confidence 0.3-0.7,
        # history 0-30 days), and local_weight is their product, capped
        # at the original 0.7 ceiling. At the extremes this reproduces
        # the exact old behaviour:
        #   confidence >= 0.7 and len(series) >= 30  -> 0.7 local / 0.3 global
        #   confidence <= 0.3 or  len(series) == 0    -> 100% global
        # In between, the blend now moves smoothly instead of jumping.
        data_factor       = float(np.clip(len(series) / 30, 0.0, 1.0))
        confidence_factor = float(np.clip((confidence - 0.3) / 0.4, 0.0, 1.0))
        local_weight       = 0.7 * data_factor * confidence_factor

        future_avg = local_weight * local_avg + (1 - local_weight) * global_avg

    else:
        future_avg = local_avg

    future_avg = max(future_avg, 0.0)

    return (
        future_avg,
        prediction_lower,
        prediction_upper,
        uncertainty,
        future_preds        # full 7-day list for chart
    )
