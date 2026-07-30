import hashlib
import logging
import numpy as np
import pandas as pd

log = logging.getLogger(__name__)


# ==========================
# STABLE PRODUCT ID
# ==========================

def stable_product_id(product, mod=1000):
    """
    Deterministic integer id for a product name, used as a categorical
    feature in the pooled global model (model_training.train_global_model,
    forecasting.generate_forecast).

    Previously this was `abs(hash(product)) % 1000` in three separate
    places. Python salts str hash() per-process (PYTHONHASHSEED) unless
    explicitly seeded, so the same product name got a different
    product_id every time the process restarted — harmless today (the
    global model is retrained fresh every pipeline run, never cached to
    disk), but fragile: if the global model is ever cached, or if
    anyone tries to compare/debug feature values across two runs, the
    id silently changes underneath them. hashlib is deterministic across
    processes and platforms, so the same product always maps to the same id.
    """
    digest = hashlib.md5(product.encode("utf-8")).hexdigest()
    return int(digest, 16) % mod


# ==========================
# STL DECOMPOSITION
# ==========================

def add_stl_features(df_feat, series, period=7):
    """
    Adds stl_trend, stl_seasonal, stl_residual as features.
    Requires statsmodels. Skips silently on failure.
    """

    from statsmodels.tsa.seasonal import STL

    if len(series) < period * 2:
        return df_feat

    try:

        stl    = STL(series.values, period=period, robust=True)
        result = stl.fit()
        n      = len(df_feat)

        df_feat['stl_trend']    = result.trend[:n]
        df_feat['stl_seasonal'] = result.seasonal[:n]
        df_feat['stl_residual'] = result.resid[:n]

        log.info("STL decomposition features added.")

    except Exception as e:
        log.warning(f"STL decomposition skipped: {e}")

    return df_feat


# ==========================
# FFT + LAG HELPERS
# ==========================

def get_dominant_period(series):

    fft_vals = np.fft.fft(series - np.mean(series))
    freqs    = np.fft.fftfreq(len(series))
    idx      = np.argmax(np.abs(fft_vals[1:])) + 1
    freq     = abs(freqs[idx])

    if freq == 0:
        return 30

    return int(1 / freq)


def get_best_lags(series, max_lag=30):

    autocorr  = [series.autocorr(lag=i) for i in range(1, max_lag)]
    best_lags = np.argsort(autocorr)[-5:] + 1

    return best_lags


# ==========================
# CROSS-PRODUCT CORRELATION
# ==========================

def get_correlated_products(df, target_product, products, top_n=2):
    """
    Returns top_n products most correlated with target_product.
    """

    correlations = []

    for product in products:

        if product == target_product:
            continue

        corr = df[target_product].corr(df[product])

        if not np.isnan(corr):
            correlations.append((product, abs(corr)))

    correlations.sort(key=lambda x: x[1], reverse=True)

    return correlations[:top_n]


def add_cross_product_features(df_feat, df, target_product):
    """
    Adds lag1 and rolling_mean of top 2 correlated products.
    Minimum correlation threshold: 0.3
    """

    products = [col for col in df.columns if col.startswith("Product")]

    if len(products) < 2:
        return df_feat

    top_corr = get_correlated_products(df, target_product, products)

    for corr_product, corr_value in top_corr:

        if corr_value < 0.3:
            continue

        safe_name = corr_product.replace("Product", "prod")

        df_feat[f'{safe_name}_lag1'] = (
            df[corr_product]
            .reset_index(drop=True)
            .shift(1)
            .values[:len(df_feat)]
        )

        df_feat[f'{safe_name}_roll7'] = (
            df[corr_product]
            .reset_index(drop=True)
            .rolling(7)
            .mean()
            .values[:len(df_feat)]
        )

        log.info(
            f"Cross-product feature added: "
            f"{corr_product} (corr={round(corr_value, 2)})"
        )

    return df_feat


# ==========================
# MAIN FEATURE BUILDER
# ==========================

def create_features(
    series,
    dates,
    seasonality=30,
    rolling_window=7,
    holiday_df=None,
    trends_df=None
):

    df_feat = pd.DataFrame()

    df_feat['y']   = series.values
    df_feat['day'] = np.arange(len(series))

    # Calendar
    df_feat['dayofweek'] = dates.dt.dayofweek
    df_feat['month']     = dates.dt.month
    df_feat['quarter']   = dates.dt.quarter

    df_feat['is_weekend'] = (
        dates.dt.dayofweek.isin([5, 6]).astype(int)
    )

    df_feat['days_since_start'] = (dates - dates.min()).dt.days

    # Multi-period Fourier
    for period in [7, 30, 365]:
        df_feat[f'sin_{period}'] = np.sin(2 * np.pi * df_feat['day'] / period)
        df_feat[f'cos_{period}'] = np.cos(2 * np.pi * df_feat['day'] / period)

    # FFT dominant period
    dominant_period    = get_dominant_period(series)
    df_feat['sin_dom'] = np.sin(2 * np.pi * df_feat['day'] / dominant_period)
    df_feat['cos_dom'] = np.cos(2 * np.pi * df_feat['day'] / dominant_period)

    # Fixed lags
    for lag in [1, 2, 7, 14, 30]:
        df_feat[f'lag{lag}'] = df_feat['y'].shift(lag)

    # Auto-selected lags
    for lag in get_best_lags(series):
        df_feat[f'auto_lag{lag}'] = df_feat['y'].shift(lag)

    # Rolling statistics
    df_feat['rolling_mean'] = df_feat['y'].rolling(rolling_window).mean()
    df_feat['ewma']         = df_feat['y'].ewm(span=rolling_window, adjust=False).mean()
    df_feat['rolling_std']  = df_feat['y'].rolling(rolling_window).std()

    # STL decomposition (green fix 3)
    df_feat = add_stl_features(df_feat, series, period=seasonality)

    # Public holidays
    if holiday_df is not None:
        holiday_df = holiday_df.reset_index(drop=True)
        for col in ['is_holiday', 'days_to_holiday', 'days_after_holiday']:
            if col in holiday_df.columns:
                df_feat[col] = holiday_df[col].values
        log.info("Holiday features merged.")

    # Google Trends
    if trends_df is not None:
        trends_df = trends_df.reset_index(drop=True)
        for col in ['trends_interest', 'trends_rolling_mean', 'trends_lag1']:
            if col in trends_df.columns:
                df_feat[col] = trends_df[col].values
        log.info("Trends features merged.")

    return df_feat.dropna()


# ==========================
# EXTENDED: WITH CROSS-PRODUCT
# ==========================

def create_features_with_cross(
    series,
    dates,
    df,
    target_product,
    seasonality=30,
    rolling_window=7,
    holiday_df=None,
    trends_df=None
):
    """
    Full feature builder including cross-product correlation features.
    Used in analyze_products instead of create_features.
    """

    df_feat = create_features(
        series, dates, seasonality,
        rolling_window, holiday_df, trends_df
    )

    df_feat = add_cross_product_features(
        df_feat.reset_index(drop=True),
        df.reset_index(drop=True),
        target_product
    )

    return df_feat.dropna()
