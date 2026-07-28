import os
import logging
import matplotlib.pyplot as plt
import shap

log = logging.getLogger(__name__)


def generate_shap_plots(model, X, product, shap_folder):

    try:
        os.makedirs(shap_folder, exist_ok=True)

        explainer  = shap.Explainer(model, X)
        shap_values = explainer(X)

        # --- Summary plot (bar) ---
        plt.figure()
        shap.summary_plot(shap_values, X, plot_type="bar", show=False)
        plt.title(f"{product} — Feature Importance (SHAP)")
        plt.tight_layout()
        bar_path = os.path.join(shap_folder, f"{product}_shap_bar.png")
        plt.savefig(bar_path, dpi=120)
        plt.close()

        # --- Beeswarm plot ---
        plt.figure()
        shap.summary_plot(shap_values, X, show=False)
        plt.title(f"{product} — SHAP Beeswarm")
        plt.tight_layout()
        bee_path = os.path.join(shap_folder, f"{product}_shap_beeswarm.png")
        plt.savefig(bee_path, dpi=120)
        plt.close()

        log.info(f"SHAP plots saved for {product} → {shap_folder}")

    except Exception as e:
        log.warning(f"SHAP plot generation failed for {product}: {e}")


def get_feature_importance(model, feature_names, top_n=5):

    importances = model.feature_importances_

    feat_imp = sorted(
        zip(feature_names, importances),
        key=lambda x: x[1],
        reverse=True
    )

    return feat_imp[:top_n]


def generate_explanation(product, top_features):

    drivers = [
        f"{feat} ({round(imp, 2)})"
        for feat, imp in top_features
    ]

    return (
        f"{product}: Key drivers → "
        + ", ".join(drivers)
    )