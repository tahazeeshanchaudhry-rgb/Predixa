import os
import logging
import joblib

log = logging.getLogger(__name__)

CACHE_FOLDER = "model_cache"
os.makedirs(CACHE_FOLDER, exist_ok=True)


def _cache_path(product, model_type):
    safe = product.replace(" ", "_")
    return os.path.join(CACHE_FOLDER, f"{safe}_{model_type}.pkl")


def save_ensemble(product, ensemble, lower_model, upper_model):
    """Save all 3 ensemble models + quantile models to disk."""

    joblib.dump(ensemble,    _cache_path(product, "ensemble"))
    joblib.dump(lower_model, _cache_path(product, "lower"))
    joblib.dump(upper_model, _cache_path(product, "upper"))

    log.info(f"Models saved for {product}")


def load_ensemble(product):
    """
    Load saved models from disk.
    Returns (ensemble, lower_model, upper_model) or None if not found.
    """

    ep = _cache_path(product, "ensemble")
    lp = _cache_path(product, "lower")
    up = _cache_path(product, "upper")

    if os.path.exists(ep) and os.path.exists(lp) and os.path.exists(up):

        ensemble    = joblib.load(ep)
        lower_model = joblib.load(lp)
        upper_model = joblib.load(up)

        log.info(f"Loaded cached models for {product}")

        return ensemble, lower_model, upper_model

    return None


def is_cache_stale(product, df):
    """
    Checks if the cached model is older than the latest data.
    If new data arrived since last training — retrain.
    Returns True if retrain needed, False if cache is fresh.
    """

    ep = _cache_path(product, "ensemble")

    if not os.path.exists(ep):
        return True  # no cache exists — must train

    cache_time = os.path.getmtime(ep)
    latest_data_time = df['Date'].max().timestamp()

    if latest_data_time > cache_time:
        log.info(f"{product} — new data detected. Retraining.")
        return True

    log.info(f"{product} — cache is fresh. Skipping training.")
    return False


def clear_cache(product=None):
    """
    Clears cache for one product or all products.
    Call this when you want to force a full retrain.
    """

    if product:
        for model_type in ["ensemble", "lower", "upper"]:
            p = _cache_path(product, model_type)
            if os.path.exists(p):
                os.remove(p)
        log.info(f"Cache cleared for {product}")

    else:
        for f in os.listdir(CACHE_FOLDER):
            os.remove(os.path.join(CACHE_FOLDER, f))
        log.info("All model cache cleared")