import os
import logging
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.metrics import mean_absolute_percentage_error
from accuracy import (
    run_backtest,
    run_rolling_accuracy,
    plot_accuracy_chart,
    plot_rolling_accuracy
)

from feature_engineering import create_features_with_cross
from model_training import train_model, train_quantile_models
from model_cache import save_ensemble, load_ensemble, is_cache_stale
from forecasting import generate_forecast
from explainability import get_feature_importance, generate_explanation, generate_shap_plots
from business_logic import (
    extract_prices_costs,
    classify_demand,
    estimate_elasticity,
    optimize_price,
    count_anomalies,
    generate_recommendation,
    calculate_reorder
)

log = logging.getLogger(__name__)


def analyze_products(
    df,
    global_model=None,
    global_features=None,
    holiday_df=None,
    trends_data=None,
    shap_folder=None,
    accuracy_folder=None,
    client_folder=None
):

    # ==========================
    # ROBUST FREQUENCY DETECTION
    # ==========================
    date_diffs  = pd.to_datetime(df['Date']).diff().dropna()
    median_days = date_diffs.dt.days.median()

    if median_days <= 1.5:
        freq                        = "D"
        seasonality, rolling_window = 30, 7
    elif median_days <= 8:
        freq                        = "W"
        seasonality, rolling_window = 12, 4
    elif median_days <= 33:
        freq                        = "M"
        seasonality, rolling_window = 12, 3
    else:
        freq                        = "Q"
        seasonality, rolling_window = 4, 2

    log.info(f"Detected frequency: {freq} (median gap: {median_days} days)")

    products       = [col for col in df.columns if col.startswith("Product")]
    prices, costs  = extract_prices_costs(df, products)
    results        = []
    forecast_lines = {}

    for product in products:

        series = df[product]

        product_trends = None
        if trends_data is not None:
            product_trends = trends_data.get(product, None)

        # Cross-product features included
        feat_df = create_features_with_cross(
            series,
            df['Date'],
            df,
            product,
            seasonality,
            rolling_window,
            holiday_df=holiday_df,
            trends_df=product_trends
        )

        if len(feat_df) < 30:
            log.warning(
                f"Skipping {product} — only {len(feat_df)} rows "
                f"after feature engineering. Need at least 30."
            )
            continue

        X = feat_df.drop(columns=['y'])
        y = feat_df['y']

        # ==========================
        # MODEL TRAINING / CACHE
        # ==========================
        feature_columns = X.columns.tolist()
        cached           = load_ensemble(product)

        if cached is not None and not is_cache_stale(product, df, feature_columns=feature_columns):

            # Use fully cached ensemble + quantile models, along with the
            # real accuracy metrics recorded when they were trained (a
            # cache hit used to report r2/rmse/mape as 0.0, which forced
            # Confidence_Score to a fake constant and made every cached
            # product look artificially "average" regardless of quality).
            ensemble, lower_model, upper_model, meta = cached
            cached_metrics = (meta or {}).get("metrics", {})
            r2   = cached_metrics.get("r2",   0.0)
            rmse = cached_metrics.get("rmse", 0.0)
            mape = cached_metrics.get("mape", 0.0)

            log.info(
                f"Using cached model for {product} — skipping training "
                f"(cached R2: {round(r2,3)}, MAPE: {round(mape,2)}%)"
            )

        else:

            log.info(f"Training model for {product}...")

            ensemble, r2, rmse, mape     = train_model(X, y)
            lower_model, upper_model     = train_quantile_models(X, y)

            # Save all models to disk for next run, along with the metrics
            # and feature signature so future cache hits stay accurate.
            save_ensemble(
                product, ensemble, lower_model, upper_model,
                metrics={"r2": r2, "rmse": rmse, "mape": mape},
                feature_columns=feature_columns,
            )

        # ==========================
        # CLAMPED CONFIDENCE SCORE
        # ==========================
        r2_clamped   = max(min(r2,   1.0), 0.0)
        rmse_term    = max(1 - rmse / (np.mean(y) + 1), 0.0)
        mape_clamped = max(min(mape, 100.0), 0.0)
        mape_term    = 1 - (mape_clamped / 100)
        confidence   = float(np.clip(
            0.5 * r2_clamped + 0.3 * rmse_term + 0.2 * mape_term,
            0.0, 1.0
        ))

        # ==========================
        # FORECAST (recursive, 5 values)
        # ==========================
        future_avg, prediction_lower, prediction_upper, uncertainty, future_preds = generate_forecast(
            ensemble,
            lower_model,
            upper_model,
            feat_df,
            series,
            confidence,
            global_model,
            global_features,
            product
        )

        # ==========================
        # BACKTEST ACCURACY
        # ==========================
        backtest_metrics = None
        rolling_windows  = []

        if accuracy_folder is not None:

            backtest_metrics = run_backtest(
                series, feat_df, ensemble,
                lower_model, upper_model, horizon=7
            )

            rolling_windows = run_rolling_accuracy(
                series, feat_df, ensemble, n_windows=4
            )

            if backtest_metrics is not None:
                plot_accuracy_chart(
                    product,
                    backtest_metrics['Actual'],
                    backtest_metrics['Predicted'],
                    output_folder=accuracy_folder
                )

            if rolling_windows:
                plot_rolling_accuracy(
                    product,
                    rolling_windows,
                    output_folder=accuracy_folder
                )

        # ==========================
        # NAIVE BASELINE COMPARISON
        # ==========================
        naive_pred        = np.full(len(y), series.iloc[-1])
        naive_mape        = mean_absolute_percentage_error(y, naive_pred) * 100
        model_beats_naive = bool(mape < naive_mape)

        log.info(
            f"Model MAPE: {round(mape, 2)}%  |  "
            f"Naive MAPE: {round(naive_mape, 2)}%  |  "
            f"Beats naive: {model_beats_naive}"
        )

        # ==========================
        # EXPLAINABILITY
        # ==========================
        xgb_model        = ensemble['xgb']['model']
        feature_names    = X.columns.tolist()
        top_features     = get_feature_importance(xgb_model, feature_names)
        explanation_text = generate_explanation(product, top_features)

        if shap_folder is not None:
            generate_shap_plots(xgb_model, X, product, shap_folder)

        # ==========================
        # ENSEMBLE WEIGHTS
        # ==========================
        xgb_w  = round(ensemble['xgb']['weight'], 2)
        lgb_w  = round(ensemble['lgb']['weight'], 2)
        cat_w  = round(ensemble['cat']['weight'], 2)
        xgb_r2 = ensemble['xgb']['r2']
        lgb_r2 = ensemble['lgb']['r2']
        cat_r2 = ensemble['cat']['r2']

        # ==========================
        # BUSINESS METRICS
        # ==========================
        price      = prices[product]
        cost       = costs[product]
        revenue    = future_avg * price
        total_cost = future_avg * cost
        profit     = revenue - total_cost
        margin     = (profit / revenue * 100) if revenue != 0 else 0

        # 7-day average baseline for growth
        baseline = series.iloc[-7:].mean() if len(series) >= 7 else series.mean()
        growth   = ((future_avg - baseline) / baseline * 100) if baseline != 0 else 0

        # Dynamic demand thresholds
        demand        = classify_demand(future_avg, series)
        num_anomalies = count_anomalies(series)

        # Log-log elasticity
        price_col  = product.replace("Product", "Price")
        elasticity = estimate_elasticity(df[price_col], series)

        optimal_price, optimal_profit = optimize_price(
            price, cost, future_avg, elasticity
        )

        decision = (
            "RESTOCK MORE"    if growth > 10  else
            "MAINTAIN"        if growth > 0   else
            "OPTIMIZE"        if growth > -10 else
            "STOP / DISCOUNT"
        )

        risk = (
            "HIGH RISK"   if confidence < 0.4 else
            "MEDIUM RISK" if confidence < 0.7 else
            "LOW RISK"
        )

        # Multi-recommendation
        all_recs       = generate_recommendation(
            profit, growth, demand, num_anomalies, confidence, margin
        )
        recommendation = " | ".join(all_recs)

        # Reorder quantity
        reorder = calculate_reorder(future_avg)

        results.append({
            "Product":                    product,
            "Growth_%":                   round(growth, 2),
            "Predicted_Demand":           round(future_avg, 2),
            "Prediction_Lower_Bound":     round(prediction_lower, 2),
            "Prediction_Upper_Bound":     round(prediction_upper, 2),
            "Forecast_Uncertainty":       round(uncertainty, 2),
            "Revenue":                    round(revenue, 2),
            "Cost":                       round(total_cost, 2),
            "Profit":                     round(profit, 2),
            "Profit_Margin_%":            round(margin, 2),
            "Demand_Level":               demand,
            "Decision":                   decision,
            "Anomalies":                  int(num_anomalies),
            "Confidence_Score":           round(confidence, 3),
            "Risk_Level":                 risk,
            "Recommendation":             recommendation,
            "All_Recommendations":        all_recs,
            "R2_Score":                   round(r2, 3),
            "RMSE":                       round(rmse, 2),
            "MAPE_%":                     round(mape, 2),
            "Naive_MAPE_%":               round(naive_mape, 2),
            "Model_Beats_Naive":          model_beats_naive,
            "XGB_R2":                     xgb_r2,
            "XGB_Weight":                 xgb_w,
            "LGB_R2":                     lgb_r2,
            "LGB_Weight":                 lgb_w,
            "CAT_R2":                     cat_r2,
            "CAT_Weight":                 cat_w,
            "Current_Price":              round(price, 2),
            "Price_Elasticity":           round(elasticity, 3),
            "Optimal_Price":              optimal_price,
            "Expected_Profit_Optimized":  optimal_profit,
            "Daily_Demand":               reorder['Daily_Demand'],
            "Safety_Stock":               reorder['Safety_Stock'],
            "Reorder_Point":              reorder['Reorder_Point'],
            "Recommended_Order_Qty":      reorder['Recommended_Order'],
            "Top_Drivers":                explanation_text,
            "Backtest_MAE":               backtest_metrics['MAE']            if backtest_metrics else None,
            "Backtest_RMSE":              backtest_metrics['RMSE']           if backtest_metrics else None,
            "Backtest_MAPE_%":            backtest_metrics['MAPE_%']         if backtest_metrics else None,
            "Backtest_SMAPE_%":           backtest_metrics['SMAPE_%']        if backtest_metrics else None,
            "Backtest_R2":                backtest_metrics['R2']             if backtest_metrics else None,
            "Backtest_WAPE_%":            backtest_metrics['WAPE_%']         if backtest_metrics else None,
            "Backtest_Grade":             backtest_metrics['Grade']          if backtest_metrics else None,
            "Backtest_Grade_Label":       backtest_metrics['Grade_Label']    if backtest_metrics else None,
        })

        # Store for chart
        forecast_lines[product] = {
            'history':      series.iloc[-60:],
            'dates':        df['Date'].iloc[-60:],
            'future_preds': future_preds,
            'last_date':    df['Date'].iloc[-1],
        }

    # ==========================
    # INDIVIDUAL CHART PER PRODUCT
    # ==========================

    for product, data in forecast_lines.items():

        fig, ax = plt.subplots(figsize=(12, 4))

        ax.plot(
            data['dates'].values,
            data['history'].values,
            label='Actual',
            color='#2196F3',
            linewidth=1.8,
            alpha=0.9
        )

        last_date    = pd.to_datetime(data['last_date'])
        future_dates = pd.date_range(
            start=last_date + pd.Timedelta(days=1),
            periods=len(data['future_preds']),
            freq='D'
        )

        ax.plot(
            future_dates,
            data['future_preds'],
            label='Forecast',
            color='#FF5722',
            linewidth=2,
            linestyle='--',
            marker='o',
            markersize=5
        )

        ax.axvline(
            x=last_date,
            color='grey',
            linestyle=':',
            linewidth=1,
            alpha=0.7,
            label='Forecast start'
        )

        ax.axvspan(
            last_date,
            future_dates[-1],
            alpha=0.05,
            color='#FF5722'
        )

        product_row = next(
            (r for r in results if r['Product'] == product), None
        )

        if product_row:
            subtitle = (
                f"Predicted Demand: {product_row['Predicted_Demand']}  |  "
                f"Growth: {product_row['Growth_%']}%  |  "
                f"Decision: {product_row['Decision']}  |  "
                f"Risk: {product_row['Risk_Level']}"
            )
            ax.text(
                0.5, 1.01, subtitle,
                transform=ax.transAxes,
                fontsize=8, color='grey', ha='center'
            )

        ax.set_title(
            f"{product} — Sales History + 7-Day Forecast",
            fontsize=13, fontweight='bold', pad=10
        )
        ax.set_xlabel("Date", fontsize=10)
        ax.set_ylabel("Sales", fontsize=10)
        ax.legend(loc='upper left', fontsize=9, framealpha=0.7)
        ax.grid(True, alpha=0.25, linestyle='--')

        plt.xticks(rotation=35, fontsize=8)
        plt.tight_layout()

        # client_folder is always supplied by both entry points (CLI and
        # API); the root-level fallback only exists for direct/ad-hoc
        # calls to analyze_products() without one. Previously this wrote
        # BOTH copies unconditionally, which (a) left stale PNGs in the
        # project root on every run and (b) raced when two pipeline runs
        # processed a product with the same name at the same time, since
        # they'd both write to the same root-level path.
        if client_folder:
            charts_folder = os.path.join(client_folder, "charts")
            os.makedirs(charts_folder, exist_ok=True)
            plt.savefig(os.path.join(charts_folder, f"forecast_{product}.png"), dpi=130, bbox_inches='tight')
        else:
            plt.savefig(f"forecast_{product}.png", dpi=130, bbox_inches='tight')

        plt.close()

        log.info(f"Individual chart saved for {product}")

    # ==========================
    # COMBINED OVERVIEW CHART
    # (small multiples — 2-column grid)
    # ==========================

    n_products = len(forecast_lines)

    if n_products > 0:

        cols      = 2
        rows      = (n_products + 1) // cols
        fig, axes = plt.subplots(
            rows, cols,
            figsize=(14, rows * 3.5),
            sharex=False
        )

        # BUG FIX: cols is hardcoded to 2, so plt.subplots(rows, 2, ...)
        # ALWAYS returns a numpy array of Axes (never a bare Axes scalar),
        # even for a single product (rows=1, cols=2 -> shape (2,)). The
        # old "axes.flatten() if n_products > 1 else [axes]" wrapped that
        # *array* in a list for the n_products==1 case instead of
        # flattening it, so axes_flat[0] was a length-2 ndarray rather
        # than an Axes — every ax.plot() call below crashed with
        # "'numpy.ndarray' object has no attribute 'plot'" for any
        # client with exactly one product. np.atleast_1d + flatten
        # handles every case uniformly.
        axes_flat = np.atleast_1d(axes).flatten()

        for idx, (product, data) in enumerate(forecast_lines.items()):

            ax = axes_flat[idx]

            ax.plot(
                data['dates'].values,
                data['history'].values,
                color='#2196F3',
                linewidth=1.2,
                label='Actual'
            )

            last_date    = pd.to_datetime(data['last_date'])
            future_dates = pd.date_range(
                start=last_date + pd.Timedelta(days=1),
                periods=len(data['future_preds']),
                freq='D'
            )

            ax.plot(
                future_dates,
                data['future_preds'],
                color='#FF5722',
                linewidth=1.5,
                linestyle='--',
                marker='o',
                markersize=3
            )

            ax.axvline(
                x=last_date,
                color='grey',
                linestyle=':',
                linewidth=0.8,
                alpha=0.7
            )

            ax.set_title(product, fontsize=10, fontweight='bold')
            ax.grid(True, alpha=0.2)
            ax.tick_params(axis='x', labelsize=7, rotation=30)
            ax.tick_params(axis='y', labelsize=7)

        # Hide unused subplots
        for idx in range(n_products, len(axes_flat)):
            axes_flat[idx].set_visible(False)

        plt.suptitle(
            "All Products — Sales History + 7-Day Forecast",
            fontsize=14, fontweight='bold', y=1.01
        )
        plt.tight_layout()

        if client_folder:
            charts_folder = os.path.join(client_folder, "charts")
            os.makedirs(charts_folder, exist_ok=True)
            plt.savefig(os.path.join(charts_folder, "forecast_overview.png"), dpi=130, bbox_inches='tight')
        else:
            plt.savefig("forecast.png", dpi=130, bbox_inches='tight')

        plt.close()

        log.info("Combined overview chart saved.")

    return pd.DataFrame(results)


def generate_insights(report_df):

    insights = []

    for _, row in report_df.iterrows():

        insights.append(
            f"{row['Product']}: {row['Recommendation']}"
        )

        insights.append(
            f"{row['Product']} confidence: "
            f"{row['Confidence_Score']}, "
            f"Risk: {row['Risk_Level']}"
        )

    return pd.DataFrame({"Insight": insights})