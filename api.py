import os
import sys
import uuid
import queue
import logging
import threading
import traceback
from datetime import datetime

from report_utils import setup_logging, sanitize_client_name

# ==========================
# LOGGING SETUP
# ==========================
setup_logging("api.log")
log = logging.getLogger(__name__)

# Load .env file
from dotenv import load_dotenv
load_dotenv()

import pandas as pd
from fastapi import FastAPI, UploadFile, File, Form, Depends, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from data_loader import load_data
from holidays_features import build_holiday_features
from trends_features import fetch_all_trends
from model_cache import clear_cache
from pipeline_core import run_pipeline, validate_price_cost_columns

# Auth + DB
from auth import get_current_user
from auth_routes import auth_router
from db import (
    init_db, create_job, update_job_status,
    complete_job, fail_job, get_job as db_get_job,
    get_jobs_for_user, get_product_limit, user_owns_client,
    reset_job_to_queued, get_recoverable_jobs,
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

    _start_workers()

    # Restart-safe recovery: any job still 'queued' or 'running' when the
    # process last stopped has its inputs persisted in the DB (see
    # db.create_job / params_json), so it can be re-enqueued here instead
    # of silently vanishing. A job whose uploaded file is gone (already
    # consumed by a run that got far enough to delete it, or the file
    # was otherwise cleaned up) can't be resumed and is marked failed
    # instead of hanging in 'queued' forever.
    recovered = 0
    for job in get_recoverable_jobs():
        saved_path = job["params"].get("saved_path")
        if saved_path and os.path.exists(saved_path):
            reset_job_to_queued(job["id"])
            _job_queue.put((job["id"], job["params"]))
            recovered += 1
        else:
            fail_job(
                job["id"],
                "Job could not be resumed after a server restart "
                "(uploaded file no longer available)."
            )
    if recovered:
        log.info(f"Recovered {recovered} job(s) that were queued/running before restart.")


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

MAX_UPLOAD_MB       = int(os.getenv("MAX_UPLOAD_MB", "25"))
MAX_CONCURRENT_JOBS = int(os.getenv("MAX_CONCURRENT_JOBS", "2"))

# ==========================
# PERSISTENT JOB QUEUE
# ==========================
# A bounded pool of MAX_CONCURRENT_JOBS worker threads pulls (job_id,
# params) off this queue — so at most that many pipeline runs (each
# doing 3x GridSearchCV per product) ever execute at once, however many
# jobs are queued. Unlike FastAPI's BackgroundTasks (which just spawns
# an unbounded threadpool task per request), each job's full input is
# already persisted to SQLite by create_job() before it's queued, so
# startup() can re-enqueue anything left queued/running after a restart
# instead of losing it.
_job_queue = queue.Queue()
_workers_started = False


def _worker_loop():
    while True:
        job_id, params = _job_queue.get()
        try:
            _process_job(job_id, params)
        except Exception:
            log.exception(f"[{job_id}] Unhandled worker error")
        finally:
            _job_queue.task_done()


def _start_workers():
    global _workers_started
    if _workers_started:
        return
    for i in range(MAX_CONCURRENT_JOBS):
        threading.Thread(
            target=_worker_loop, daemon=True, name=f"pipeline-worker-{i}"
        ).start()
    _workers_started = True
    log.info(f"Started {MAX_CONCURRENT_JOBS} pipeline worker thread(s).")


def _process_job(job_id, params):
    """Unpacks a queued job's persisted params and runs the pipeline."""
    saved_path = params.get("saved_path")
    if not saved_path or not os.path.exists(saved_path):
        fail_job(job_id, "Uploaded file no longer available.")
        return

    _run_pipeline(
        job_id,
        saved_path,
        params.get("client_name", ""),
        params.get("user_id"),
        params.get("country_code", ""),
        params.get("trends_keywords", ""),
        params.get("enable_shap", False),
        params.get("enable_accuracy", False),
        params.get("force_retrain", False),
    )


def _list_chart_files(client_folder):
    """Maps chart filename -> absolute path for every PNG generated for this job."""
    charts_folder = os.path.join(client_folder, "charts")
    charts = {}
    if os.path.isdir(charts_folder):
        for fname in sorted(os.listdir(charts_folder)):
            charts[fname] = os.path.join(charts_folder, fname)
    return charts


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
        df = load_data(saved_path)

        missing_cols = validate_price_cost_columns(df)
        if missing_cols:
            fail_job(job_id, f"Missing columns: {missing_cols}")
            return

        products = [c for c in df.columns if c.startswith("Product")]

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
        # TRAIN + ANALYSE + SAVE REPORTS
        # ==========================
        result = run_pipeline(
            df,
            client_name,
            holiday_df=holiday_df,
            trends_data=trends_data,
            enable_shap=enable_shap,
            enable_accuracy=enable_accuracy,
            force_retrain=force_retrain,
            output_root=OUTPUT_FOLDER,
            header_color="6366F1",
        )

        # ==========================
        # CLEAN RESPONSE
        # ==========================
        report_copy = result['report_df'].copy()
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
            'client':            result['safe_name'],
            'timestamp':         result['timestamp'],
            'products_analyzed': len(report_records),
            'report':            report_records,
            'files': {
                'excel':  result['excel_path'],
                'pdf':    result['pdf_path'],
                'charts': _list_chart_files(result['client_folder']),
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
# OWNERSHIP HELPER (dedupes the job-lookup + access-check
# that used to be copy-pasted in every /jobs and /download endpoint)
# ==========================

def _get_owned_job(job_id: str, user: dict):
    """
    Looks up a job and verifies it belongs to `user`.
    Returns (job, None) on success, or (None, JSONResponse) with the
    404/403 body to return as-is.
    """
    job = db_get_job(job_id)

    if job is None:
        return None, JSONResponse(
            status_code=404,
            content={"error": f"Job '{job_id}' not found"}
        )

    if job.get("user_id") != user["id"]:
        return None, JSONResponse(
            status_code=403,
            content={"error": "Access denied"}
        )

    return job, None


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

    if len(contents) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds the {MAX_UPLOAD_MB}MB upload limit."
        )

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

    # Sanitize once up-front so the DB record, the output folder, and the
    # report title all agree on the same name (previously the DB stored
    # the raw client_name while the folder used a sanitized version).
    safe_client_name = sanitize_client_name(client_name)

    # Every input the pipeline needs is persisted with the job (not just
    # held in memory), so it can be replayed by startup() if the process
    # restarts before a worker gets to it.
    params = {
        "saved_path":      saved_path,
        "client_name":     safe_client_name,
        "user_id":         user["id"],
        "country_code":    country_code,
        "trends_keywords": trends_keywords,
        "enable_shap":     enable_shap,
        "enable_accuracy": enable_accuracy,
        "force_retrain":   force_retrain,
    }

    # Create job in DB
    job_id = str(uuid.uuid4())[:12]
    create_job(job_id, safe_client_name, user["id"], params=params)

    # Hand off to the worker pool (see _start_workers / _worker_loop)
    _job_queue.put((job_id, params))

    log.info(f"Job {job_id} queued for client: {safe_client_name} (user={user['username']})")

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

    job, err = _get_owned_job(job_id, user)
    if err:
        return err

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


# ==========================
# DOWNLOADS
# Job-scoped, not path-scoped: the caller supplies a job_id (which
# /jobs/{job_id} already proved they own), and the server resolves the
# actual file path from that job's own stored results. This replaces the
# old `?path=...` contract, which let any authenticated user read any
# file on disk that the server process could see (IDOR / path traversal).
# ==========================

@app.get("/download/pdf")
def download_pdf(job_id: str, user = Depends(get_current_user)):
    job, err = _get_owned_job(job_id, user)
    if err:
        return err

    path = (job.get("result") or {}).get("files", {}).get("pdf")
    if not path or not os.path.exists(path):
        return JSONResponse(status_code=404, content={"error": "File not found"})

    return FileResponse(
        path,
        media_type="application/pdf",
        filename=os.path.basename(path)
    )


@app.get("/download/excel")
def download_excel(job_id: str, user = Depends(get_current_user)):
    job, err = _get_owned_job(job_id, user)
    if err:
        return err

    path = (job.get("result") or {}).get("files", {}).get("excel")
    if not path or not os.path.exists(path):
        return JSONResponse(status_code=404, content={"error": "File not found"})

    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=os.path.basename(path)
    )


@app.get("/download/chart")
def download_chart(job_id: str, name: str, user = Depends(get_current_user)):
    """`name` must match a chart filename returned in the job's own
    files.charts map (e.g. from GET /jobs/{job_id}) — arbitrary names
    are rejected rather than resolved against the filesystem."""
    job, err = _get_owned_job(job_id, user)
    if err:
        return err

    charts = (job.get("result") or {}).get("files", {}).get("charts", {})
    path = charts.get(name)
    if not path or not os.path.exists(path):
        return JSONResponse(status_code=404, content={"error": "Chart not found"})

    return FileResponse(
        path,
        media_type="image/png",
        filename=os.path.basename(path)
    )


@app.get("/reports/{client_name}")
def list_reports(client_name: str, user = Depends(get_current_user)):
    """Lists report files for a client — only if the requesting user
    has at least one job recorded under that client name."""

    safe_name = sanitize_client_name(client_name)

    if not user_owns_client(user["id"], safe_name):
        return JSONResponse(status_code=403, content={"error": "Access denied"})

    root   = os.path.realpath(OUTPUT_FOLDER)
    folder = os.path.realpath(os.path.join(OUTPUT_FOLDER, safe_name))

    if not (folder == root or folder.startswith(root + os.sep)):
        return JSONResponse(status_code=400, content={"error": "Invalid client name"})

    if not os.path.exists(folder):
        return JSONResponse(
            status_code=404,
            content={"error": f"No reports found for '{client_name}'"}
        )

    files = []
    for walk_root, dirs, filenames in os.walk(folder):
        for fname in filenames:
            full_path = os.path.join(walk_root, fname)
            files.append({
                "name":    fname,
                "path":    full_path,
                "size_kb": round(os.path.getsize(full_path) / 1024, 1)
            })
    return {
        "client":      safe_name,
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
