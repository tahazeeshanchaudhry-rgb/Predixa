import os
import sys
import logging
from datetime import datetime

# ==========================
# LOGGING SETUP
# ==========================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s  %(levelname)s  %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("run.log", mode='a')
    ]
)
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

from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.utils import get_column_letter

from data_loader import load_data
from model_training import train_global_model
from analysis import analyze_products, generate_insights
from pdf_report import generate_pdf
from holidays_features import get_country_code, build_holiday_features
from trends_features import get_trends_keywords, fetch_all_trends


# ==========================
# YELLOW FIX 5: EXCEL FORMATTING
# ==========================

def _save_excel(report_df, excel_path):
    """
    Saves report with conditional formatting:
    - Green/red on Profit, Growth, Risk, Decision, Margin
    - Bold blue headers
    - Frozen top row
    - Auto column widths
    """

    report_df.to_excel(excel_path, index=False)

    wb = load_workbook(excel_path)
    ws = wb.active

    # Bold + colored headers
    for cell in ws[1]:
        cell.font      = Font(bold=True, color="FFFFFF")
        cell.fill      = PatternFill("solid", fgColor="2196F3")
        cell.alignment = Alignment(horizontal="center")

    ws.freeze_panes = "A2"

    headers = [cell.value for cell in ws[1]]

    def col_idx(name):
        return headers.index(name) + 1 if name in headers else None

    profit_col   = col_idx("Profit")
    margin_col   = col_idx("Profit_Margin_%")
    risk_col     = col_idx("Risk_Level")
    growth_col   = col_idx("Growth_%")
    decision_col = col_idx("Decision")
    naive_col    = col_idx("Model_Beats_Naive")

    green  = PatternFill("solid", fgColor="C8E6C9")
    red    = PatternFill("solid", fgColor="FFCDD2")
    yellow = PatternFill("solid", fgColor="FFF9C4")
    orange = PatternFill("solid", fgColor="FFE0B2")

    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):

        for cell in row:

            col = cell.column

            if profit_col and col == profit_col:
                try:
                    cell.fill = green if float(cell.value) >= 0 else red
                except (TypeError, ValueError):
                    pass

            if margin_col and col == margin_col:
                try:
                    v = float(cell.value)
                    if v >= 20:
                        cell.fill = green
                    elif v >= 10:
                        cell.fill = yellow
                    else:
                        cell.fill = red
                except (TypeError, ValueError):
                    pass

            if growth_col and col == growth_col:
                try:
                    cell.fill = green if float(cell.value) >= 0 else red
                except (TypeError, ValueError):
                    pass

            if risk_col and col == risk_col:
                val = str(cell.value)
                if val == "HIGH RISK":
                    cell.fill = red
                elif val == "MEDIUM RISK":
                    cell.fill = orange
                elif val == "LOW RISK":
                    cell.fill = green

            if decision_col and col == decision_col:
                val = str(cell.value)
                if val == "RESTOCK MORE":
                    cell.fill = green
                elif val == "MAINTAIN":
                    cell.fill = yellow
                elif val == "OPTIMIZE":
                    cell.fill = orange
                elif val == "STOP / DISCOUNT":
                    cell.fill = red

            if naive_col and col == naive_col:
                val = str(cell.value)
                cell.fill = green if val == "True" else red

    # Auto column widths
    for col_cells in ws.columns:
        max_len    = 0
        col_letter = get_column_letter(col_cells[0].column)
        for cell in col_cells:
            try:
                max_len = max(max_len, len(str(cell.value)))
            except Exception:
                pass
        ws.column_dimensions[col_letter].width = min(max_len + 4, 40)

    wb.save(excel_path)
    log.info(f"Excel saved with formatting → {excel_path}")


# ==========================
# MAIN
# ==========================

def main():

    client_name = (
        input("Enter Client Name: ")
        .strip()
        .replace(" ", "_")
    )

    file_path = input("Enter dataset path: ").strip()

    client_folder = os.path.join("clients", client_name)
    os.makedirs(client_folder, exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

    df = load_data(file_path)

    products = [col for col in df.columns if col.startswith("Product")]
    product_ids = [p.replace("Product", "") for p in products]

    missing_cols = []
    for pid in product_ids:
        if f"Price{pid}" not in df.columns:
            missing_cols.append(f"Price{pid}")
        if f"Cost{pid}" not in df.columns:
            missing_cols.append(f"Cost{pid}")

    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")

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
    shap_folder = None

    use_shap = input(
        "\n➕ Generate SHAP explainability plots? (y/n): "
    ).strip().lower()

    if use_shap == 'y':
        shap_folder = os.path.join(client_folder, "shap_plots")
        os.makedirs(shap_folder, exist_ok=True)
        log.info(f"SHAP plots will be saved to: {shap_folder}")
    else:
        log.info("Skipping SHAP plots.")
    # ==========================
    # ACCURACY MEASUREMENT
    # ==========================
    
    accuracy_folder = None

    use_accuracy = input(
        "\n➕ Run forecast accuracy measurement (backtest)? (y/n): "
    ).strip().lower()

    if use_accuracy == 'y':
        accuracy_folder = os.path.join(client_folder, "accuracy")
        os.makedirs(accuracy_folder, exist_ok=True)
        log.info(f"Accuracy charts will be saved to: {accuracy_folder}")
    else:
        log.info("Skipping accuracy measurement.")

    # ==========================
    # CACHE CONTROL
    # ==========================
    from model_cache import clear_cache

    force_retrain = input(
        "\n🔄 Force retrain all models? (y = retrain, n = use cache): "
    ).strip().lower()

    if force_retrain == 'y':
        clear_cache()
        log.info("Cache cleared — all models will retrain.")
    else:
        log.info("Using cached models where available.")
    # ==========================
    # TRAIN + ANALYSE
    # ==========================
    global_model, global_features = train_global_model(df)

    report_df = analyze_products(
        df,
        global_model,
        global_features,
        holiday_df=holiday_df,
        trends_data=trends_data,
        shap_folder=shap_folder,
        accuracy_folder=accuracy_folder,
        client_folder=client_folder
    )

    insights_df = generate_insights(report_df)

    excel_path = os.path.join(client_folder, f"report_{timestamp}.xlsx")
    pdf_path   = os.path.join(client_folder, f"report_{timestamp}.pdf")

    # YELLOW FIX 5: formatted Excel
    _save_excel(report_df, excel_path)

    generate_pdf(
        client_name,
        report_df,
        insights_df,
        "forecast.png",
        pdf_path,
        shap_folder=shap_folder,
        client_folder=client_folder
    )

    log.info("Project completed successfully!")
    log.info(f"Excel → {excel_path}")
    log.info(f"PDF   → {pdf_path}")


if __name__ == "__main__":
    main()