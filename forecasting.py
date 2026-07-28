import logging
import numpy as np
import pandas as pd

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
    """

    xgb_pred = ensemble['xgb']['model'].predict(input_row)[0]
    lgb_pred = ensemble['lgb']['model'].predict(input_row)[0]
    cat_pred = ensemble['cat']['model'].predict(input_row)[0]

    return (
        ensemble['xgb']['weight'] * xgb_pred +
        ensemble['lgb']['weight'] * lgb_pred +
        ensemble['cat']['weight'] * cat_pred
    )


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

        pred       = _ensemble_predict(ensemble, input_row)
        lower_pred = lower_model.predict(input_row)[0]
        upper_pred = upper_model.predict(input_row)[0]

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
        global_row['product_id'] = abs(hash(product)) % 1000

        for step in range(horizon):

            row_for_global = global_row.copy()

            for col in global_features:
                if col not in row_for_global.columns:
                    row_for_global[col] = 0

            row_for_global = row_for_global[global_features]

            g_pred = global_model.predict(row_for_global)[0]
            global_future_preds.append(g_pred)

            new_global_row = global_row.copy()
            new_global_row = _update_row(
                new_global_row, g_pred, step, global_history
            )
            new_global_row['product_id'] = abs(hash(product)) % 1000
            global_history.append(g_pred)
            global_row = new_global_row

    # ==========================
    # BLEND LOCAL + GLOBAL
    # ==========================
    local_avg = np.mean(future_preds)

    if len(global_future_preds) > 0:

        global_avg = np.mean(global_future_preds)

        if len(series) < 30 or confidence < 0.5:
            future_avg = global_avg
        else:
            future_avg = 0.7 * local_avg + 0.3 * global_avg

    else:
        future_avg = local_avg

    return (
        future_avg,
        prediction_lower,
        prediction_upper,
        uncertainty,
        future_preds        # full 7-day list for chart
    )
