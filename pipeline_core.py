"""
pipeline_core.py — the part of the Predixa pipeline shared by both entry
points: the interactive CLI (main.py) and the FastAPI background job
(api.py's _run_pipeline).

Both previously duplicated this entire block (column validation, output
folder setup, cache control, global+per-product model training, and
report generation) with only cosmetic differences. main.py and api.py now
each just gather their own inputs (interactive prompts vs HTTP form
fields / already-fetched holiday & trends data) and call run_pipeline().
"""

import os
import logging
from datetime import datetime

from model_training import train_global_model
from analysis import analyze_products, generate_insights
from pdf_report import generate_pdf
from model_cache import clear_cache
from report_utils import save_formatted_excel, sanitize_client_name

log = logging.getLogger(__name__)


def validate_price_cost_columns(df):
    """
    Every ProductX column needs a matching PriceX and CostX column.
    Returns the list of missing column names (empty list = OK).
    """
    products = [c for c in df.columns if c.startswith("Product")]
    missing = []
    for p in products:
        pid = p.replace("Product", "")
        if f"Price{pid}" not in df.columns:
            missing.append(f"Price{pid}")
        if f"Cost{pid}" not in df.columns:
            missing.append(f"Cost{pid}")
    return missing


def run_pipeline(
    df,
    client_name,
    holiday_df=None,
    trends_data=None,
    enable_shap=False,
    enable_accuracy=False,
    force_retrain=False,
    output_root="clients",
    header_color="2196F3",
):
    """
    Runs the shared part of the Predixa pipeline on an already-loaded
    DataFrame:

      1. Validate required Price*/Cost* columns.
      2. Set up the per-client output folder tree.
      3. Optionally clear the model cache (force_retrain).
      4. Train the pooled global model + per-product ensembles.
      5. Generate the Excel + PDF reports.

    `holiday_df` / `trends_data` are pre-built by the caller (the CLI
    builds them from interactive prompts, the API builds them from form
    fields) — this function just consumes them.

    Raises ValueError if required Price*/Cost* columns are missing.

    Returns a dict: {
        'safe_name', 'timestamp', 'client_folder',
        'shap_folder', 'accuracy_folder',
        'report_df', 'insights_df',
        'excel_path', 'pdf_path',
    }
    """

    missing_cols = validate_price_cost_columns(df)
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")

    safe_name     = sanitize_client_name(client_name)
    timestamp     = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    client_folder = os.path.join(output_root, safe_name)
    os.makedirs(client_folder, exist_ok=True)

    shap_folder = None
    if enable_shap:
        shap_folder = os.path.join(client_folder, "shap_plots")
        os.makedirs(shap_folder, exist_ok=True)

    accuracy_folder = None
    if enable_accuracy:
        accuracy_folder = os.path.join(client_folder, "accuracy")
        os.makedirs(accuracy_folder, exist_ok=True)

    if force_retrain:
        clear_cache()
        log.info("Cache cleared — all models will retrain.")

    global_model, global_features = train_global_model(df)

    report_df = analyze_products(
        df,
        global_model,
        global_features,
        holiday_df=holiday_df,
        trends_data=trends_data,
        shap_folder=shap_folder,
        accuracy_folder=accuracy_folder,
        client_folder=client_folder,
    )

    insights_df = generate_insights(report_df)

    excel_path = os.path.join(client_folder, f"report_{timestamp}.xlsx")
    pdf_path   = os.path.join(client_folder, f"report_{timestamp}.pdf")

    save_formatted_excel(report_df, excel_path, header_color=header_color)

    generate_pdf(
        safe_name,
        report_df,
        insights_df,
        "forecast.png",
        pdf_path,
        shap_folder=shap_folder,
        client_folder=client_folder,
    )

    return {
        'safe_name':        safe_name,
        'timestamp':        timestamp,
        'client_folder':    client_folder,
        'shap_folder':      shap_folder,
        'accuracy_folder':  accuracy_folder,
        'report_df':        report_df,
        'insights_df':      insights_df,
        'excel_path':       excel_path,
        'pdf_path':         pdf_path,
    }
