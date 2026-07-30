"""
report_utils.py — shared helpers used by both entry points (main.py CLI and api.py).

Extracted to remove duplication:
  - setup_logging()        (was copy-pasted in main.py and api.py)
  - save_formatted_excel() (was copy-pasted in main.py and api.py as _save_excel)
  - sanitize_client_name() (was inline ".strip().replace(' ', '_')" in both,
                             which did not strip path separators / '..' —
                             hardened here to prevent path traversal via the
                             client name into the clients/ output folder)
"""

import re
import sys
import logging

from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.utils import get_column_letter


# ==========================
# LOGGING
# ==========================

def setup_logging(log_file: str) -> None:
    """
    Configures the root logger (stdout + file handler) once, the same way
    main.py and api.py each used to duplicate via logging.basicConfig().
    Every module keeps calling `logging.getLogger(__name__)` as before —
    this just wires up the handlers those loggers propagate to.
    """
    # Windows consoles often default stdout to a legacy codepage (cp1252)
    # that can't encode characters used elsewhere in log messages (e.g.
    # the '→' in model_training.py's "XGB → R2: ..."), which raised a
    # non-fatal but noisy UnicodeEncodeError/"--- Logging error ---" on
    # every such line. Reconfiguring stdout to UTF-8 fixes it without
    # touching every log message; falls back silently if stdout doesn't
    # support reconfigure (e.g. fully redirected/non-interactive).
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except (AttributeError, ValueError):
        pass

    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s  %(levelname)s  %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(log_file, mode='a', encoding='utf-8'),
        ]
    )


# ==========================
# CLIENT NAME SANITIZATION
# ==========================

def sanitize_client_name(name: str) -> str:
    """
    Turns a user-supplied client name into a safe folder-name component.

    Prevents path traversal (e.g. "../../etc", "a/b\\c") from escaping the
    clients/ or uploads/ output directories, while leaving ordinary names
    ("Acme Corp", "ali-test2") byte-identical to the old
    `.strip().replace(" ", "_")` behaviour.
    """
    name = (name or "").strip().replace(" ", "_")
    name = name.replace("..", "")
    name = re.sub(r'[\\/]+', '_', name)
    name = re.sub(r'[^A-Za-z0-9_\-\.]', '', name)
    name = name.strip("._")
    return name[:80] or "client"


# ==========================
# EXCEL FORMATTING
# ==========================

def save_formatted_excel(report_df, excel_path, header_color="2196F3"):
    """
    Saves report with conditional formatting:
    - Bold header row in `header_color`
    - Green/red/yellow/orange highlighting on Profit, Margin, Growth,
      Risk, Decision, Model_Beats_Naive
    - Frozen top row
    - Auto column widths

    `header_color` lets each caller keep its own brand color
    (CLI report uses blue "2196F3", API report uses indigo "6366F1")
    without duplicating the whole function.
    """

    report_df.to_excel(excel_path, index=False)

    wb = load_workbook(excel_path)
    ws = wb.active

    for cell in ws[1]:
        cell.font      = Font(bold=True, color="FFFFFF")
        cell.fill      = PatternFill("solid", fgColor=header_color)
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
