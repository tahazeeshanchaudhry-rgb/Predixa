<p align="center">
  <img src="assets/logos/predixa-light.svg" width="240" alt="Predixa" />
</p>

<p align="center">
  <b>Know what sells before it sells.</b><br/>
  AI-powered demand forecasting, price optimization, and business intelligence for growing retailers.
</p>

---

Predixa turns a plain sales spreadsheet into a full forecasting report: a 7-day demand
forecast per product, profit-optimal pricing, reorder quantities, risk scoring, and
plain-language recommendations — backed by an explainable machine-learning ensemble
instead of a black box.

## What it does

Upload a CSV/Excel file with daily sales, price, and cost columns per product, and Predixa:

- Trains a **3-model gradient-boosting ensemble** (XGBoost + LightGBM + CatBoost) per
  product, weighted-blended by cross-validated R².
- Produces a **7-day forecast with prediction intervals** (P10/P90 via quantile regression),
  blended with a pooled global model for products with limited history.
- Estimates **price elasticity** from historical price/demand data and finds the
  profit-optimal price.
- Calculates **reorder point and safety stock** from predicted demand and lead time.
- Flags **anomalies**, assigns a **risk level** and **confidence score**, and generates
  plain-language recommendations ("Scale aggressively", "Consider discontinuation", etc.).
- Explains every forecast with **SHAP** feature-importance plots.
- **Backtests** every model against real held-out data and grades it A+ through F.
- Exports a color-coded **Excel** workbook and a full **PDF** report with charts.

## Architecture

```mermaid
flowchart LR
    A[Upload CSV/Excel] --> B[FastAPI /analyze]
    B --> C[(SQLite: users, jobs)]
    B --> D[Persistent job queue]
    D --> E[Worker pool]
    E --> F[Feature engineering<br/>calendar · Fourier · lags · STL · holidays · trends]
    F --> G[Per-product ensemble<br/>XGBoost + LightGBM + CatBoost]
    G --> H[Recursive 7-day forecast<br/>+ quantile bounds]
    H --> I[Business logic<br/>pricing · reorder · risk · recommendations]
    I --> J[Excel + PDF report]
    E -.poll status.-> K[React dashboard]
    J --> K
```

A background worker pool (bounded by `MAX_CONCURRENT_JOBS`) pulls jobs off a persistent
queue backed by SQLite — job inputs are stored with the job record, so a job still queued
or running when the server restarts is recovered and re-run automatically instead of being
lost.

## Tech stack

| Layer | Tools |
|---|---|
| **ML** | XGBoost, LightGBM, CatBoost, scikit-learn, SHAP, statsmodels (STL decomposition) |
| **Backend** | FastAPI, SQLite, JWT auth (python-jose + passlib/bcrypt) |
| **Reports** | openpyxl (Excel), ReportLab (PDF), matplotlib |
| **Frontend** | React + Vite (primary), Streamlit (alternate dashboard) |
| **Testing** | pytest |

## Key ML design choices

- **Adaptive hyperparameter grids and CV folds** based on dataset size — small datasets
  get shallow, regularized trees and fewer CV splits; larger ones can go deeper.
- **Early stopping** on the final fit using a chronological holdout, so each model finds
  its own optimal boosting round instead of always training to the grid's fixed ceiling.
- **R²-weighted ensemble blending** — better-performing models get more say in the final
  prediction, falling back to an equal blend if every model scores poorly.
- **Global + local model blending** — a pooled model trained across all products fills in
  for products with too little history, with the blend weight scaling smoothly with
  confidence and data size (no hard cutoffs/discontinuities).
- **Recursive multi-step forecasting** with full feature state (lags, rolling stats, EWMA,
  Fourier terms) properly recomputed at every step, not just the target value.
- **Backtesting against real held-out data**, not just training-time cross-validation, with
  six metrics (MAE, RMSE, MAPE, SMAPE, R², WAPE) and an A+–F grade.

## Project structure

```
├── api.py                  # FastAPI backend (auth, jobs, pipeline)
├── main.py                 # Interactive CLI entry point
├── pipeline_core.py         # Shared orchestration used by both entry points
├── data_loader.py            # CSV/Excel ingestion
├── feature_engineering.py     # Calendar/Fourier/lag/rolling/STL/cross-product features
├── model_training.py           # Ensemble training, early stopping, global model
├── model_cache.py               # Disk cache: models + metrics + feature signature
├── forecasting.py                # Recursive multi-step forecasting
├── accuracy.py                    # Backtesting and accuracy grading
├── explainability.py               # SHAP plots
├── business_logic.py                # Pricing, elasticity, reorder, recommendations
├── analysis.py                       # Orchestrates the above per product + charts
├── pdf_report.py / report_utils.py    # Excel/PDF report generation
├── auth.py / auth_routes.py / db.py    # JWT auth + SQLite persistence
├── tests/                               # pytest unit tests
└── predixa-dashboard/predixa-dashboard/  # React + Vite frontend
```

## Getting started

**Backend**

```bash
pip install -r requirements.txt
cp .env.example .env        # fill in JWT_SECRET_KEY etc.
python run_api.py           # serves the API on :8000
```

**Frontend**

```bash
cd predixa-dashboard/predixa-dashboard
cp .env.example .env        # set VITE_API_URL if not localhost:8000
npm install
npm run dev
```

**Tests**

```bash
pytest
```

**CLI** (no server needed)

```bash
python main.py
```

## Input format

A CSV/Excel file with a `Date` column and, per product `X`, three columns:
`ProductX` (units sold), `PriceX`, `CostX`.

## License

MIT — see [LICENSE](LICENSE).
