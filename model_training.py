import logging
import numpy as np
import pandas as pd

from sklearn.base import clone
from sklearn.model_selection import TimeSeriesSplit, GridSearchCV
from sklearn.metrics import (
    r2_score,
    mean_squared_error,
    mean_absolute_percentage_error
)

from xgboost  import XGBRegressor
from lightgbm import LGBMRegressor
from catboost import CatBoostRegressor

from feature_engineering import create_features, stable_product_id

log = logging.getLogger(__name__)


# ==========================
# ADAPTIVE PARAM GRIDS
# ==========================

def _get_param_grid(model_type, n_rows):
    """
    Returns param grid adapted to dataset size.
    Small datasets need shallow trees + more regularization.
    Large datasets can afford deeper trees.
    """

    if n_rows < 100:
        # Small dataset — keep it simple to avoid overfitting
        xgb = {
            'n_estimators':  [50, 100],
            'max_depth':     [2, 3],
            'learning_rate': [0.05, 0.1],
            'min_child_weight': [3, 5],
            'subsample':     [0.8],
        }
        lgb = {
            'n_estimators':  [50, 100],
            'max_depth':     [2, 3],
            'learning_rate': [0.05, 0.1],
            'min_child_samples': [5, 10],
            'subsample':     [0.8],
        }
        cat = {
            'iterations':    [50, 100],
            'depth':         [2, 3],
            'learning_rate': [0.05, 0.1],
            'l2_leaf_reg':   [3, 5],
        }

    elif n_rows < 365:
        # Medium dataset
        xgb = {
            'n_estimators':  [100, 200],
            'max_depth':     [3, 5],
            'learning_rate': [0.03, 0.05, 0.1],
            'min_child_weight': [1, 3],
            'subsample':     [0.8, 1.0],
        }
        lgb = {
            'n_estimators':  [100, 200],
            'max_depth':     [3, 5],
            'learning_rate': [0.03, 0.05, 0.1],
            'min_child_samples': [5, 10],
            'subsample':     [0.8, 1.0],
        }
        cat = {
            'iterations':    [100, 200],
            'depth':         [3, 5],
            'learning_rate': [0.03, 0.05, 0.1],
            'l2_leaf_reg':   [1, 3],
        }

    else:
        # Large dataset — can go deeper
        xgb = {
            'n_estimators':  [200, 400],
            'max_depth':     [4, 6, 8],
            'learning_rate': [0.01, 0.03, 0.05],
            'min_child_weight': [1, 3],
            'subsample':     [0.8, 1.0],
            'colsample_bytree': [0.8, 1.0],
        }
        lgb = {
            'n_estimators':  [200, 400],
            'max_depth':     [4, 6, 8],
            'learning_rate': [0.01, 0.03, 0.05],
            'min_child_samples': [5, 20],
            'subsample':     [0.8, 1.0],
        }
        cat = {
            'iterations':    [200, 400],
            'depth':         [4, 6, 8],
            'learning_rate': [0.01, 0.03, 0.05],
            'l2_leaf_reg':   [1, 3, 5],
        }

    grids = {'xgb': xgb, 'lgb': lgb, 'cat': cat}
    return grids[model_type]


def _get_cv_splits(n_rows):
    """
    Adaptive CV splits based on dataset size.
    Never use more splits than data can support.
    Minimum 20 rows per fold guaranteed.
    """

    if n_rows < 60:
        return 2
    elif n_rows < 120:
        return 3
    elif n_rows < 250:
        return 4
    else:
        return 5


# ==========================
# EARLY-STOPPED FINAL FIT
# ==========================

def _fit_with_early_stopping(best_estimator, X, y, validation_fraction=0.15,
                              min_train_rows=20, stopping_rounds=20):
    """
    Refits the grid-search winner using early stopping against a
    chronological holdout tail, instead of just training for whatever
    n_estimators GridSearchCV happened to pick.

    GridSearchCV only chooses n_estimators from a handful of discrete
    grid values (e.g. [200, 400] for larger datasets) — it can't find an
    optimum in between, and always trains for the full count with no
    signal for when the model starts overfitting. Early stopping uses a
    real validation slice to find the actual best round count, then
    refits on 100% of the data at that round count so the deployed model
    still benefits from every row (not just the rows used to find the
    stopping point).

    Falls back to a plain full-data fit — the original behaviour — if
    there isn't enough data for a meaningful holdout, or if anything
    about the early-stopping call fails (e.g. a model type this doesn't
    know how to early-stop).
    """

    def _plain_fit():
        m = clone(best_estimator)
        m.fit(X, y)
        return m

    n_valid = max(int(len(X) * validation_fraction), 5)
    if len(X) - n_valid < min_train_rows:
        return _plain_fit()

    X_train, X_valid = X.iloc[:-n_valid], X.iloc[-n_valid:]
    y_train, y_valid = y.iloc[:-n_valid], y.iloc[-n_valid:]

    probe = clone(best_estimator)

    try:
        if isinstance(probe, XGBRegressor):
            probe.set_params(early_stopping_rounds=stopping_rounds)
            probe.fit(X_train, y_train, eval_set=[(X_valid, y_valid)], verbose=False)
            best_rounds = probe.best_iteration + 1

        elif isinstance(probe, LGBMRegressor):
            import lightgbm as lgb
            probe.fit(
                X_train, y_train,
                eval_set=[(X_valid, y_valid)],
                callbacks=[lgb.early_stopping(stopping_rounds, verbose=False)],
            )
            best_rounds = probe.best_iteration_

        elif isinstance(probe, CatBoostRegressor):
            probe.fit(
                X_train, y_train,
                eval_set=(X_valid, y_valid),
                early_stopping_rounds=stopping_rounds,
                verbose=False,
            )
            best_rounds = probe.get_best_iteration() + 1

        else:
            return _plain_fit()

    except Exception as e:
        log.warning(f"Early stopping failed ({type(probe).__name__}: {e}); using full-data fit.")
        return _plain_fit()

    if not best_rounds or best_rounds <= 0:
        return _plain_fit()

    round_param = "n_estimators" if hasattr(best_estimator, "n_estimators") else "iterations"
    final_model = clone(best_estimator)
    try:
        final_model.set_params(**{round_param: int(best_rounds)})
    except Exception:
        pass

    final_model.fit(X, y)
    return final_model


# ==========================
# TRAIN SINGLE MODEL
# ==========================

def _train_single(base_model, param_grid, X, y, tscv):
    """
    Grid search CV for one model.
    Returns (best_estimator, r2, rmse, mape).
    Fits the best model once on full data (with early stopping) at the end.
    """

    grid = GridSearchCV(
        base_model,
        param_grid,
        cv=tscv,
        scoring='neg_root_mean_squared_error',
        n_jobs=-1,
        refit=True
    )

    grid.fit(X, y)
    model = _fit_with_early_stopping(grid.best_estimator_, X, y)

    # Evaluate using CV folds
    r2_list, rmse_list, mape_list = [], [], []

    for train_idx, test_idx in tscv.split(X):

        X_train = X.iloc[train_idx]
        X_test  = X.iloc[test_idx]
        y_train = y.iloc[train_idx]
        y_test  = y.iloc[test_idx]

        # Fit this fold's model the *same way* the deployed model is fit
        # (_fit_with_early_stopping, using sklearn.clone() internally so
        # every constructor param — random_state, verbosity/silent, etc.
        # — matches grid.best_estimator_, not just the searched
        # hyperparameters). Using the identical fitting procedure here
        # and for `model` above matters because these fold metrics
        # directly set the ensemble blend weights (xgb_w/lgb_w/cat_w) and
        # the client-facing Confidence_Score — if folds were evaluated
        # with a different fitting procedure than the deployed model
        # actually uses, those numbers would describe a model that isn't
        # the one making predictions.
        fold_model = _fit_with_early_stopping(grid.best_estimator_, X_train, y_train)

        y_pred = fold_model.predict(X_test)

        r2_list.append(r2_score(y_test, y_pred))
        rmse_list.append(np.sqrt(mean_squared_error(y_test, y_pred)))

        # Safe MAPE — skip zero actuals
        mask = y_test != 0
        if mask.sum() > 0:
            mape_list.append(
                mean_absolute_percentage_error(
                    y_test[mask], y_pred[mask]
                ) * 100
            )

    r2   = np.mean(r2_list)   if r2_list   else 0.0
    rmse = np.mean(rmse_list) if rmse_list else 0.0
    mape = np.mean(mape_list) if mape_list else 0.0

    return model, r2, rmse, mape


# ==========================
# TRAIN ENSEMBLE (3 MODELS)
# ==========================

def train_model(X, y):
    """
    Trains XGBoost + LightGBM + CatBoost with:
    - Adaptive param grids based on dataset size
    - Adaptive CV splits based on dataset size
    - Performance-weighted blending
    - Safe MAPE (skips zero actuals)
    Returns (ensemble_dict, blended_r2, blended_rmse, blended_mape)
    """

    n_rows = len(X)
    n_splits = _get_cv_splits(n_rows)
    tscv = TimeSeriesSplit(n_splits=n_splits)

    log.info(f"Dataset: {n_rows} rows → using {n_splits}-fold CV")

    log.info("Training XGBoost...")
    xgb_model, xgb_r2, xgb_rmse, xgb_mape = _train_single(
        XGBRegressor(random_state=42, verbosity=0),
        _get_param_grid('xgb', n_rows),
        X, y, tscv
    )
    log.info(f"XGB → R2: {round(xgb_r2,3)}  MAPE: {round(xgb_mape,2)}%")

    log.info("Training LightGBM...")
    lgb_model, lgb_r2, lgb_rmse, lgb_mape = _train_single(
        LGBMRegressor(random_state=42, verbose=-1),
        _get_param_grid('lgb', n_rows),
        X, y, tscv
    )
    log.info(f"LGB → R2: {round(lgb_r2,3)}  MAPE: {round(lgb_mape,2)}%")

    log.info("Training CatBoost...")
    cat_model, cat_r2, cat_rmse, cat_mape = _train_single(
        CatBoostRegressor(random_state=42, silent=True),
        _get_param_grid('cat', n_rows),
        X, y, tscv
    )
    log.info(f"CAT → R2: {round(cat_r2,3)}  MAPE: {round(cat_mape,2)}%")

    # Performance-weighted blend using R2
    raw_weights = np.array([
        max(xgb_r2, 0),
        max(lgb_r2, 0),
        max(cat_r2, 0)
    ])

    total = raw_weights.sum()
    weights = raw_weights / total if total > 0 else np.array([1/3, 1/3, 1/3])

    xgb_w, lgb_w, cat_w = weights

    log.info(
        f"Blend weights → XGB: {round(xgb_w,2)}  "
        f"LGB: {round(lgb_w,2)}  "
        f"CAT: {round(cat_w,2)}"
    )

    blended_r2   = xgb_w*xgb_r2   + lgb_w*lgb_r2   + cat_w*cat_r2
    blended_rmse = xgb_w*xgb_rmse + lgb_w*lgb_rmse  + cat_w*cat_rmse
    blended_mape = xgb_w*xgb_mape + lgb_w*lgb_mape  + cat_w*cat_mape

    ensemble = {
        'xgb': {'model': xgb_model, 'weight': xgb_w, 'r2': round(xgb_r2, 3)},
        'lgb': {'model': lgb_model, 'weight': lgb_w, 'r2': round(lgb_r2, 3)},
        'cat': {'model': cat_model, 'weight': cat_w, 'r2': round(cat_r2, 3)},
    }

    return ensemble, blended_r2, blended_rmse, blended_mape


# ==========================
# QUANTILE MODELS (XGB)
# ==========================

def train_quantile_models(X, y):

    n_rows = len(X)

    params = {
        'n_estimators':  100 if n_rows < 100 else 200,
        'max_depth':     3   if n_rows < 100 else 5,
        'learning_rate': 0.05,
        'random_state':  42,
        'verbosity':     0,
    }

    lower_model = XGBRegressor(
        objective='reg:quantileerror',
        quantile_alpha=0.1,
        **params
    )

    upper_model = XGBRegressor(
        objective='reg:quantileerror',
        quantile_alpha=0.9,
        **params
    )

    lower_model.fit(X, y)
    upper_model.fit(X, y)

    return lower_model, upper_model


# ==========================
# GLOBAL MODEL (XGB)
# ==========================

def train_global_model(df):

    products    = [col for col in df.columns if col.startswith("Product")]
    global_data = []

    for product in products:

        series  = df[product]
        feat_df = create_features(series, df['Date'])

        if len(feat_df) < 10:
            continue

        feat_df['product_id'] = stable_product_id(product)
        global_data.append(feat_df)

    if len(global_data) == 0:
        log.warning("Not enough data for global model.")
        return None, None

    global_df = pd.concat(global_data)
    X_global  = global_df.drop(columns=['y'])
    y_global  = global_df['y']

    n_rows = len(X_global)

    model = XGBRegressor(
        n_estimators=200 if n_rows > 200 else 100,
        max_depth=5 if n_rows > 200 else 3,
        learning_rate=0.05,
        random_state=42,
        verbosity=0
    )

    model.fit(X_global, y_global)
    log.info("Global model trained successfully.")

    return model, X_global.columns.tolist()