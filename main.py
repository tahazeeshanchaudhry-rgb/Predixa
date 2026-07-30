import os
import sys
import logging

from report_utils import setup_logging

# ==========================
# LOGGING SETUP
# ==========================
setup_logging("run.log")
log = logging.getLogger(__name__)

# ── Relaunch in CMD window if not already there ──
if os.name == 'nt' and 'PROMPT' not in os.environ:
    import subprocess
    script = os.path.abspath(__file__)
    folder = os.path.dirname(script)
    cmd = f'start cmd /K "cd /d {folder} && py -3.9 {script}"'
    subprocess.run(cmd, shell=True)
    sys.exit()
# ─────────────────────────────────────────────────

from data_loader import load_data
from holidays_features import get_country_code, build_holiday_features
from trends_features import get_trends_keywords, fetch_all_trends
from pipeline_core import run_pipeline


# ==========================
# MAIN
# ==========================

def main():

    client_name = input("Enter Client Name: ").strip()
    file_path   = input("Enter dataset path: ").strip()

    df = load_data(file_path)

    products = [col for col in df.columns if col.startswith("Product")]

    # ==========================
    # PUBLIC HOLIDAYS
    # ==========================
    holiday_df = None

    use_holidays = input(
        "\n➕ Add Public Holidays feature? (y/n): "
    ).strip().lower()

    if use_holidays == 'y':
        country_code = get_country_code()
        holiday_df   = build_holiday_features(df['Date'], country_code)
        log.info("Holiday features ready.")
    else:
        log.info("Skipping holidays.")

    # ==========================
    # GOOGLE TRENDS
    # ==========================
    trends_data = None

    use_trends = input(
        "\n➕ Add Google Trends feature? (y/n): "
    ).strip().lower()

    if use_trends == 'y':
        keyword_map = get_trends_keywords(products)
        if keyword_map:
            trends_data = fetch_all_trends(df, keyword_map)
            log.info("Google Trends features ready.")
        else:
            log.info("No keywords entered. Skipping trends.")
    else:
        log.info("Skipping Google Trends.")

    # ==========================
    # SHAP PLOTS
    # ==========================
    use_shap = input(
        "\n➕ Generate SHAP explainability plots? (y/n): "
    ).strip().lower() == 'y'

    if use_shap:
        log.info("SHAP plots will be generated.")
    else:
        log.info("Skipping SHAP plots.")

    # ==========================
    # ACCURACY MEASUREMENT
    # ==========================
    use_accuracy = input(
        "\n➕ Run forecast accuracy measurement (backtest)? (y/n): "
    ).strip().lower() == 'y'

    if use_accuracy:
        log.info("Accuracy charts will be generated.")
    else:
        log.info("Skipping accuracy measurement.")

    # ==========================
    # CACHE CONTROL
    # ==========================
    force_retrain = input(
        "\n🔄 Force retrain all models? (y = retrain, n = use cache): "
    ).strip().lower() == 'y'

    if not force_retrain:
        log.info("Using cached models where available.")

    # ==========================
    # RUN SHARED PIPELINE
    # ==========================
    result = run_pipeline(
        df,
        client_name,
        holiday_df=holiday_df,
        trends_data=trends_data,
        enable_shap=use_shap,
        enable_accuracy=use_accuracy,
        force_retrain=force_retrain,
        header_color="2196F3",
    )

    log.info("Project completed successfully!")
    log.info(f"Excel → {result['excel_path']}")
    log.info(f"PDF   → {result['pdf_path']}")


if __name__ == "__main__":
    main()
