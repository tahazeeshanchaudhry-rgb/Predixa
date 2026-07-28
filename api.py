import os
import sys
import uuid
import logging
import traceback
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
        logging.FileHandler("api.log", mode='a', encoding='utf-8')
    ]
)
log = logging.getLogger(__name__)

# Load .env file
from dotenv import load_dotenv
load_dotenv()

import pandas as pd
from fastapi import FastAPI, UploadFile, File, Form, BackgroundTasks, Depends, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.utils import get_column_letter

from data_loader import load_data
from model_training import train_global_model
from analysis import analyze_products, generate_insights
from pdf_report import generate_pdf
from holidays_features import build_holiday_features
from trends_features import fetch_all_trends
from model_cache import clear_cache

# Auth + DB
from auth import get_current_user
from auth_routes import auth_router
from db import (
    init_db, create_job, update_job_status,
    complete_job, fail_job, get_job as db_get_job,
    get_jobs_for_user, get_product_limit,
)


# ==========================
# APP SETUP
# ==========================

app = FastAPI(
    title="Predixa API",
    description=(
        "Know what sells before it sells. "
        "AI-powered demand forecasting, price optimization, "
        "SHAP explainability and business intelligence for growing businesses."
    ),
    version="3.0.0"
)

# Mount auth routes (/auth/register, /auth/login, /auth/me)
app.include_router(auth_router)


# ==========================
# STARTUP — init database
# ==========================

@app.on_event("startup")
def startup():
    init_db()
    log.info("Database ready.")


# ==========================
# CORS
# Set CORS_ORIGINS env var in production
# e.g. CORS_ORIGINS=https://yourfrontend.com
# ==========================

_raw_origins = os.getenv("CORS_ORIGINS", "*")

if _raw_origins == "*":
    allowed_origins = ["*"]
    log.warning("CORS open to all origins — set CORS_ORIGINS before going live.")
else:
    allowed_origins = [o.strip() for o in _raw_origins.split(",")]
    log.info(f"CORS restricted to: {allowed_origins}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_FOLDER = "uploads"
OUTPUT_FOLDER = "clients"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)


# ==========================
# EXCEL FORMATTER
# ==========================

def _save_excel(report_df, excel_path):

    report_df.to_excel(excel_path, index=False)

    wb = load_workbook(excel_path)
    ws = wb.active

    for cell in ws[1]:
        cell.font      = Font(bold=True, color="FFFFFF")
        cell.fill      = PatternFill("solid", fgColor="6366F1")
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
                    cell.fill = green if v >= 20 else yellow if v >= 10 else red
                except (TypeError, ValueError):
                    pass

            if growth_col and col == growth_col:
                try:
                    cell.fill = green if float(cell.value) >= 0 else red
                except (TypeError, ValueError):
                    pass

            if risk_col and col == risk_col:
                val = str(cell.value)
                if val == "HIGH RISK":     cell.fill = red
                elif val == "MEDIUM RISK": cell.fill = orange
                elif val == "LOW RISK":    cell.fill = green

            if decision_col and col == decision_col:
                val = str(cell.value)
                if val == "RESTOCK MORE":      cell.fill = green
                elif val == "MAINTAIN":        cell.fill = yellow
                elif val == "OPTIMIZE":        cell.fill = orange
                elif val == "STOP / DISCOUNT": cell.fill = red

            if naive_col and col == naive_col:
                cell.fill = green if str(cell.value) == "True" else red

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


# ==========================
# CORE PIPELINE RUNNER
# ==========================

def _run_pipeline(
    job_id,
    saved_path,
    client_name,
    user_id,
    country_code,
    trends_keywords,
    enable_shap,
    enable_accuracy,
    force_retrain
):
    """
    Runs the full Predixa pipeline in the background.
    Writes status + results to SQLite via db.py (survives restarts).
    """

    try:

        update_job_status(job_id, 'running')
        log.info(f"[{job_id}] Pipeline started for client: {client_name}")

        # ==========================
        # LOAD + VALIDATE
        # ==========================
        df       = load_data(saved_path)
        products = [c for c in df.columns if c.startswith("Product")]

        missing_cols = []
        for p in products:
            pid = p.replace("Product", "")
            if f"Price{pid}" not in df.columns:
                missing_cols.append(f"Price{pid}")
            if f"Cost{pid}" not in df.columns:
                missing_cols.append(f"Cost{pid}")

        if missing_cols:
            fail_job(job_id, f"Missing columns: {missing_cols}")
            return

        # ==========================
        # OUTPUT FOLDERS
        # ==========================
        safe_name     = client_name.strip().replace(" ", "_")
        timestamp     = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        client_folder = os.path.join(OUTPUT_FOLDER, safe_name)
        os.makedirs(client_folder, exist_ok=True)

        shap_folder     = None
        accuracy_folder = None

        if enable_shap:
            shap_folder = os.path.join(client_folder, "shap_plots")
            os.makedirs(shap_folder, exist_ok=True)

        if enable_accuracy:
            accuracy_folder = os.path.join(client_folder, "accuracy")
            os.makedirs(accuracy_folder, exist_ok=True)

        # ==========================
        # CACHE CONTROL
        # ==========================
        if force_retrain:
            clear_cache()
            log.info(f"[{job_id}] Cache cleared — full retrain.")

        # ==========================
        # HOLIDAYS
        # ==========================
        holiday_df = None

        if country_code.strip():
            try:
                holiday_df = build_holiday_features(
                    df['Date'],
                    country_code.strip().upper()
                )
                log.info(f"[{job_id}] Holiday features ready.")
            except Exception as e:
                log.warning(f"[{job_id}] Holidays failed: {e}")

        # ==========================
        # GOOGLE TRENDS
        # ==========================
        trends_data = None

        if trends_keywords.strip():
            keywords_list = [k.strip() for k in trends_keywords.split(",")]
            keyword_map   = {}
            for i, product in enumerate(products):
                if i < len(keywords_list) and keywords_list[i]:
                    keyword_map[product] = keywords_list[i]
            if keyword_map:
                try:
                    trends_data = fetch_all_trends(df, keyword_map)
                    log.info(f"[{job_id}] Trends features ready.")
                except Exception as e:
                    log.warning(f"[{job_id}] Trends failed: {e}")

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

        # ==========================
        # SAVE OUTPUTS
        # ==========================
        excel_path = os.path.join(client_folder, f"report_{timestamp}.xlsx")
        pdf_path   = os.path.join(client_folder, f"report_{timestamp}.pdf")

        _save_excel(report_df, excel_path)

        generate_pdf(
            safe_name,
            report_df,
            insights_df,
            "forecast.png",
            pdf_path,
            shap_folder=shap_folder,
            client_folder=client_folder
        )

        # ==========================
        # CLEAN RESPONSE
        # ==========================
        report_copy = report_df.copy()
        if 'All_Recommendations' in report_copy.columns:
            report_copy['All_Recommendations'] = report_copy[
                'All_Recommendations'
            ].apply(
                lambda x: x if isinstance(x, str) else " | ".join(x)
            )

        report_records = report_copy.where(
            report_copy.notna(), None
        ).to_dict(orient="records")

        complete_job(job_id, {
            'client':            safe_name,
            'timestamp':         timestamp,
            'products_analyzed': len(report_records),
            'report':            report_records,
            'files': {
                'excel': excel_path,
                'pdf':   pdf_path,
            }
        })

        log.info(f"[{job_id}] Pipeline completed successfully.")

    except Exception as e:

        log.error(f"[{job_id}] Pipeline failed: {e}")
        fail_job(job_id, f"{str(e)}\n\n{traceback.format_exc()}")

    finally:
        if os.path.exists(saved_path):
            os.remove(saved_path)


# ==========================
# ENDPOINTS
# ==========================

@app.get("/")
def health_check():
    """Health check — confirms API is running."""
    return {
        "status":  "running",
        "version": "3.0.0",
        "brand":   "Predixa",
        "message": "Predixa API is live — Know what sells before it sells.",
        "auth":    "JWT"
    }


@app.get("/status")
def api_status():
    """Returns total jobs and their statuses from DB."""
    import sqlite3
    from db import DB_PATH
    try:
        with sqlite3.connect(DB_PATH) as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) FROM jobs GROUP BY status"
            ).fetchall()
        counts = {r[0]: r[1] for r in rows}
        return {
            "total_jobs": sum(counts.values()),
            "running":    counts.get("running", 0),
            "done":       counts.get("done",    0),
            "failed":     counts.get("failed",  0),
            "queued":     counts.get("queued",  0),
        }
    except Exception:
        return {"total_jobs": 0, "running": 0, "done": 0, "failed": 0}


@app.post("/analyze", status_code=202)
async def analyze(
    background_tasks: BackgroundTasks,
    file:             UploadFile = File(...,
                      description="CSV or Excel sales file"),
    client_name:      str = Form(...,
                      description="Client name"),
    country_code:     str = Form(default="",
                      description="2-letter country code for holidays e.g. PK, US"),
    trends_keywords:  str = Form(default="",
                      description="Comma-separated search keywords per product e.g. 'sugar,rice'"),
    enable_shap:      bool = Form(default=False,
                      description="Generate SHAP explainability plots"),
    enable_accuracy:  bool = Form(default=False,
                      description="Run backtest accuracy measurement"),
    force_retrain:    bool = Form(default=False,
                      description="Force full model retrain, ignore cache"),
    user = Depends(get_current_user),
):
    """
    Requires: Authorization: Bearer <token>
    Plan limits: free=2, starter=10, growth=30, pro=unlimited
    """

    # Read file bytes once
    contents = await file.read()

    # Check product count against plan limit
    import io
    try:
        if file.filename.endswith(".csv"):
            preview = pd.read_csv(io.BytesIO(contents), nrows=1)
        else:
            preview = pd.read_excel(io.BytesIO(contents), nrows=1)
        n_products = sum(1 for c in preview.columns if c.startswith("Product"))
    except Exception:
        n_products = 0

    limit = get_product_limit(user["plan"])
    if n_products > limit:
        raise HTTPException(
            status_code=402,
            detail=(
                f"Your '{user['plan']}' plan supports up to {limit} products. "
                f"This file has {n_products}. Please upgrade."
            )
        )

    # Save uploaded file
    session_id = str(uuid.uuid4())[:8]
    ext        = os.path.splitext(file.filename)[1]
    saved_path = os.path.join(UPLOAD_FOLDER, f"{session_id}{ext}")

    with open(saved_path, "wb") as f:
        f.write(contents)

    # Create job in DB
    job_id = str(uuid.uuid4())[:12]
    create_job(job_id, client_name, user["id"])

    # Run pipeline in background
    background_tasks.add_task(
        _run_pipeline,
        job_id,
        saved_path,
        client_name,
        user["id"],
        country_code,
        trends_keywords,
        enable_shap,
        enable_accuracy,
        force_retrain
    )

    log.info(f"Job {job_id} queued for client: {client_name} (user={user['username']})")

    return JSONResponse(
        status_code=202,
        content={
            "job_id":   job_id,
            "status":   "queued",
            "message":  "Pipeline started. Poll /jobs/{job_id} for results.",
            "poll_url": f"/jobs/{job_id}"
        }
    )


@app.get("/jobs/{job_id}")
def get_job(job_id: str, user = Depends(get_current_user)):
    """
    Poll this endpoint to check job progress.
    Users can only access their own jobs.
    """

    job = db_get_job(job_id)

    if job is None:
        return JSONResponse(
            status_code=404,
            content={"error": f"Job '{job_id}' not found"}
        )

    # Security: users can only see their own jobs
    if job.get("user_id") != user["id"]:
        return JSONResponse(
            status_code=403,
            content={"error": "Access denied"}
        )

    if job['status'] == 'running':
        return JSONResponse(
            status_code=202,
            content={
                "job_id":  job_id,
                "status":  "running",
                "message": "Pipeline is still running. Check again in 30 seconds."
            }
        )

    if job['status'] == 'failed':
        return JSONResponse(
            status_code=500,
            content={
                "job_id": job_id,
                "status": "failed",
                "error":  job.get('error'),
            }
        )

    return JSONResponse(
        status_code=200,
        content={"job_id": job_id, **job}
    )


@app.get("/jobs")
def list_jobs(user = Depends(get_current_user)):
    """List current user's last 50 jobs."""
    return get_jobs_for_user(user["id"])


@app.get("/download/pdf")
def download_pdf(path: str, user = Depends(get_current_user)):
    if not os.path.exists(path):
        return JSONResponse(status_code=404, content={"error": "File not found"})
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=os.path.basename(path)
    )


@app.get("/download/excel")
def download_excel(path: str, user = Depends(get_current_user)):
    if not os.path.exists(path):
        return JSONResponse(status_code=404, content={"error": "File not found"})
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=os.path.basename(path)
    )


@app.get("/download/chart")
def download_chart(path: str, user = Depends(get_current_user)):
    if not os.path.exists(path):
        return JSONResponse(status_code=404, content={"error": "File not found"})
    return FileResponse(
        path,
        media_type="image/png",
        filename=os.path.basename(path)
    )


@app.get("/reports/{client_name}")
def list_reports(client_name: str, user = Depends(get_current_user)):
    folder = os.path.join(OUTPUT_FOLDER, client_name)
    if not os.path.exists(folder):
        return JSONResponse(
            status_code=404,
            content={"error": f"No reports found for '{client_name}'"}
        )
    files = []
    for root, dirs, filenames in os.walk(folder):
        for fname in filenames:
            full_path = os.path.join(root, fname)
            files.append({
                "name":    fname,
                "path":    full_path,
                "size_kb": round(os.path.getsize(full_path) / 1024, 1)
            })
    return {
        "client":      client_name,
        "total_files": len(files),
        "files":       files
    }


@app.delete("/cache")
def clear_model_cache(user = Depends(get_current_user)):
    try:
        clear_cache()
        return {"message": "Model cache cleared successfully"}
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})