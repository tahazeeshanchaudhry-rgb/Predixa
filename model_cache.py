import os
import logging
import joblib

log = logging.getLogger(__name__)

CACHE_FOLDER = "model_cache"
os.makedirs(CACHE_FOLDER, exist_ok=True)


def _cache_path(product, model_type):
    safe = product.replace(" ", "_")
    return os.path.join(CACHE_FOLDER, f"{safe}_{model_type}.pkl")


def save_ensemble(product, ensemble, lower_model, upper_model, metrics=None, feature_columns=None):
    """
    Save all 3 ensemble models + quantile models to disk, plus a small
    metadata file recording the training metrics (r2/rmse/mape) and the
    exact feature-column list used to train them.

    The metadata is what lets a later cache *hit* report the model's real
    accuracy instead of a placeholder, and lets is_cache_stale() detect
    "the feature set changed since this model was trained" (e.g. holidays
    or trends got toggled on) instead of silently reusing a model whose
    expected input columns no longer match.
    """

    joblib.dump(ensemble,    _cache_path(product, "ensemble"))
    joblib.dump(lower_model, _cache_path(product, "lower"))
    joblib.dump(upper_model, _cache_path(product, "upper"))
    joblib.dump(
        {
            "metrics":         metrics or {},
            "feature_columns": list(feature_columns) if feature_columns else [],
        },
        _cache_path(product, "meta"),
    )

    log.info(f"Models saved for {product}")


def load_ensemble(product):
    """
    Load saved models from disk.
    Returns (ensemble, lower_model, upper_model, meta) or None if not found.
    `meta` is {'metrics': {...}, 'feature_columns': [...]}, or None for
    cache files written before this metadata existed.
    """

    ep = _cache_path(product, "ensemble")
    lp = _cache_path(product, "lower")
    up = _cache_path(product, "upper")
    mp = _cache_path(product, "meta")

    if os.path.exists(ep) and os.path.exists(lp) and os.path.exists(up):

        ensemble    = joblib.load(ep)
        lower_model = joblib.load(lp)
        upper_model = joblib.load(up)
        meta        = joblib.load(mp) if os.path.exists(mp) else None

        log.info(f"Loaded cached models for {product}")

        return ensemble, lower_model, upper_model, meta

    return None


def is_cache_stale(product, df, feature_columns=None):
    """
    Checks whether the cached model should be retrained:
      - no cache exists yet
      - newer data has arrived since the model was trained
      - the feature set has changed since the cache was written
        (e.g. holidays/trends/cross-product features toggled), so the
        model's expected input columns no longer match this run's
      - the cache predates metadata tracking (no feature signature to
        compare against) — treated as stale so it self-heals into the
        new cache format on the next training run

    Returns True if retrain needed, False if cache is fresh.
    """

    ep = _cache_path(product, "ensemble")
    mp = _cache_path(product, "meta")

    if not os.path.exists(ep):
        return True  # no cache exists — must train

    cache_time = os.path.getmtime(ep)
    latest_data_time = df['Date'].max().timestamp()

    if latest_data_time > cache_time:
        log.info(f"{product} — new data detected. Retraining.")
        return True

    if feature_columns is not None:
        if not os.path.exists(mp):
            log.info(f"{product} — cache predates feature tracking. Retraining.")
            return True

        meta           = joblib.load(mp)
        cached_columns = meta.get("feature_columns")

        if cached_columns != list(feature_columns):
            log.info(f"{product} — feature set changed since caching. Retraining.")
            return True

    log.info(f"{product} — cache is fresh. Skipping training.")
    return False


def clear_cache(product=None):
    """
    Clears cache for one product or all products.
    Call this when you want to force a full retrain.
    """

    if product:
        for model_type in ["ensemble", "lower", "upper", "meta"]:
            p = _cache_path(product, model_type)
            if os.path.exists(p):
                os.remove(p)
        log.info(f"Cache cleared for {product}")

    else:
        for f in os.listdir(CACHE_FOLDER):
            os.remove(os.path.join(CACHE_FOLDER, f))
        log.info("All model cache cleared")