"""
dashboard.py — Smart Business Report | Premium Streamlit Dashboard
Run with:  streamlit run dashboard.py
Requires:  pip install streamlit plotly requests
"""

import os
import time
import requests
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime

# ──────────────────────────────────────────────
# CONFIG
# ──────────────────────────────────────────────
# Configurable via SBR_API_URL env var — previously hardcoded, which
# meant this dashboard could only ever talk to a backend on localhost.
API_URL = os.getenv("SBR_API_URL", "http://localhost:8000")
st.set_page_config(
    page_title="Smart Business Report",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ──────────────────────────────────────────────
# GLOBAL CSS  — dark luxury theme
# ──────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;600;700&family=DM+Mono:wght@400;500&family=Playfair+Display:wght@700&display=swap');

/* ── Reset & Base ── */
*, *::before, *::after { box-sizing: border-box; }

html, body, [data-testid="stAppViewContainer"] {
    background: #07090F !important;
    color: #E2E8F0 !important;
    font-family: 'DM Sans', sans-serif !important;
}

[data-testid="stAppViewContainer"] > .main {
    background: #07090F !important;
}

/* Hide Streamlit chrome */
#MainMenu, footer, header,
[data-testid="stToolbar"],
[data-testid="stDecoration"] { display: none !important; }

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background: #0D1117 !important;
    border-right: 1px solid #1E2530 !important;
}
[data-testid="stSidebar"] * { color: #94A3B8 !important; }

/* ── Inputs ── */
input, textarea, select,
[data-baseweb="input"] input,
[data-baseweb="textarea"] textarea {
    background: #0D1117 !important;
    border: 1px solid #1E2530 !important;
    color: #E2E8F0 !important;
    border-radius: 8px !important;
    font-family: 'DM Sans', sans-serif !important;
}
input:focus, textarea:focus {
    border-color: #F59E0B !important;
    box-shadow: 0 0 0 3px rgba(245,158,11,0.15) !important;
}

/* ── Buttons ── */
.stButton > button {
    background: linear-gradient(135deg, #F59E0B, #D97706) !important;
    color: #07090F !important;
    border: none !important;
    border-radius: 8px !important;
    font-family: 'DM Sans', sans-serif !important;
    font-weight: 600 !important;
    font-size: 14px !important;
    padding: 10px 24px !important;
    transition: all 0.2s ease !important;
    letter-spacing: 0.02em !important;
}
.stButton > button:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 8px 25px rgba(245,158,11,0.35) !important;
}

/* Secondary button */
.stButton.secondary > button {
    background: #1E2530 !important;
    color: #E2E8F0 !important;
}

/* ── File uploader ── */
[data-testid="stFileUploader"] {
    background: #0D1117 !important;
    border: 2px dashed #1E2530 !important;
    border-radius: 12px !important;
    padding: 20px !important;
    transition: border-color 0.2s !important;
}
[data-testid="stFileUploader"]:hover {
    border-color: #F59E0B !important;
}

/* ── Select boxes ── */
[data-baseweb="select"] > div {
    background: #0D1117 !important;
    border: 1px solid #1E2530 !important;
    color: #E2E8F0 !important;
    border-radius: 8px !important;
}

/* ── Tabs ── */
[data-baseweb="tab-list"] {
    background: #0D1117 !important;
    border-radius: 10px !important;
    padding: 4px !important;
    gap: 4px !important;
}
[data-baseweb="tab"] {
    background: transparent !important;
    color: #64748B !important;
    border-radius: 8px !important;
    font-family: 'DM Sans', sans-serif !important;
    font-weight: 500 !important;
}
[aria-selected="true"][data-baseweb="tab"] {
    background: #1E2530 !important;
    color: #F59E0B !important;
}

/* ── Progress bar ── */
[data-testid="stProgress"] > div > div {
    background: linear-gradient(90deg, #F59E0B, #FBBF24) !important;
    border-radius: 4px !important;
}

/* ── Divider ── */
hr { border-color: #1E2530 !important; }

/* ── Expander ── */
[data-testid="stExpander"] {
    background: #0D1117 !important;
    border: 1px solid #1E2530 !important;
    border-radius: 10px !important;
}

/* ── Scrollbar ── */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: #07090F; }
::-webkit-scrollbar-thumb { background: #1E2530; border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: #F59E0B; }

/* ── Custom card styles ── */
.sbr-card {
    background: #0D1117;
    border: 1px solid #1E2530;
    border-radius: 14px;
    padding: 20px 24px;
    margin-bottom: 12px;
    transition: border-color 0.2s;
}
.sbr-card:hover { border-color: #2E3A4A; }

.sbr-metric-card {
    background: #0D1117;
    border: 1px solid #1E2530;
    border-radius: 12px;
    padding: 18px 20px;
    text-align: center;
}

.sbr-header {
    font-family: 'Playfair Display', serif;
    font-size: 2.2rem;
    font-weight: 700;
    background: linear-gradient(135deg, #F59E0B, #FBBF24, #FCD34D);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    line-height: 1.2;
    margin-bottom: 6px;
}

.sbr-subheader {
    color: #475569;
    font-size: 14px;
    font-weight: 400;
    letter-spacing: 0.05em;
    text-transform: uppercase;
}

.sbr-label {
    color: #64748B;
    font-size: 11px;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    margin-bottom: 4px;
}

.sbr-value {
    color: #E2E8F0;
    font-size: 22px;
    font-weight: 600;
    font-family: 'DM Mono', monospace;
}

.sbr-value-sm {
    color: #E2E8F0;
    font-size: 15px;
    font-weight: 500;
}

.grade-badge {
    display: inline-block;
    padding: 4px 14px;
    border-radius: 99px;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.05em;
    font-family: 'DM Mono', monospace;
}

.decision-badge {
    display: inline-block;
    padding: 5px 14px;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.03em;
}

.risk-dot {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    margin-right: 6px;
}

.nav-btn {
    display: block;
    width: 100%;
    padding: 10px 14px;
    margin-bottom: 4px;
    border-radius: 8px;
    border: none;
    background: transparent;
    color: #64748B;
    font-family: 'DM Sans', sans-serif;
    font-size: 14px;
    font-weight: 500;
    text-align: left;
    cursor: pointer;
    transition: all 0.15s;
}
.nav-btn:hover { background: #1E2530; color: #E2E8F0; }
.nav-btn.active { background: #1E2530; color: #F59E0B; }

.pulse {
    display: inline-block;
    width: 10px; height: 10px;
    background: #10B981;
    border-radius: 50%;
    animation: pulse 1.5s infinite;
    margin-right: 8px;
}
@keyframes pulse {
    0%, 100% { opacity: 1; transform: scale(1); }
    50% { opacity: 0.5; transform: scale(1.3); }
}

.tag {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 99px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.04em;
    margin-right: 4px;
}

.gold-line {
    height: 2px;
    background: linear-gradient(90deg, #F59E0B, transparent);
    border: none;
    margin: 16px 0;
}

.stAlert { border-radius: 10px !important; }
</style>
""", unsafe_allow_html=True)


# ──────────────────────────────────────────────
# SESSION STATE INIT
# ──────────────────────────────────────────────
def init_state():
    defaults = {
        "token":      None,
        "user":       None,
        "page":       "login",
        "job_id":     None,
        "job_result": None,
        "auth_mode":  "login",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()


# ──────────────────────────────────────────────
# API HELPERS
# ──────────────────────────────────────────────
def auth_headers():
    return {"Authorization": f"Bearer {st.session_state.token}"}

def api_post(endpoint, json=None, data=None, files=None, public=False):
    headers = {} if public else auth_headers()
    try:
        r = requests.post(f"{API_URL}{endpoint}", json=json, data=data, files=files, headers=headers, timeout=30)
        return r
    except requests.exceptions.ConnectionError:
        st.error("❌ Cannot connect to API. Make sure `run_api.py` is running.")
        return None

def api_get(endpoint, public=False):
    headers = {} if public else auth_headers()
    try:
        r = requests.get(f"{API_URL}{endpoint}", headers=headers, timeout=15)
        return r
    except requests.exceptions.ConnectionError:
        st.error("❌ Cannot connect to API.")
        return None

def navigate(page):
    st.session_state.page = page
    st.rerun()


# ──────────────────────────────────────────────
# COLOUR HELPERS
# ──────────────────────────────────────────────
def grade_color(grade):
    return {
        "A+": ("#10B981", "#022C22"),
        "A":  ("#34D399", "#022C22"),
        "B":  ("#60A5FA", "#0C1A2E"),
        "C":  ("#F59E0B", "#1C1000"),
        "D":  ("#FB923C", "#1C0A00"),
        "F":  ("#EF4444", "#200000"),
    }.get(grade, ("#64748B", "#111827"))

def decision_style(decision):
    return {
        "RESTOCK MORE":    ("background:#022C22;color:#10B981;border:1px solid #10B98144",),
        "MAINTAIN":        ("background:#1C1000;color:#F59E0B;border:1px solid #F59E0B44",),
        "OPTIMIZE":        ("background:#0C1A2E;color:#60A5FA;border:1px solid #60A5FA44",),
        "STOP / DISCOUNT": ("background:#200000;color:#EF4444;border:1px solid #EF444444",),
    }.get(decision, ("background:#1E2530;color:#94A3B8;border:1px solid #1E2530",))

def risk_color(risk):
    return {"HIGH RISK": "#EF4444", "MEDIUM RISK": "#F59E0B", "LOW RISK": "#10B981"}.get(risk, "#64748B")


# ──────────────────────────────────────────────
# SIDEBAR NAVIGATION
# ──────────────────────────────────────────────
def render_sidebar():
    with st.sidebar:
        st.markdown("""
        <div style='padding:20px 8px 24px'>
            <div style='font-family:"Playfair Display",serif;font-size:1.3rem;font-weight:700;
                        background:linear-gradient(135deg,#F59E0B,#FCD34D);
                        -webkit-background-clip:text;-webkit-text-fill-color:transparent;
                        background-clip:text;margin-bottom:4px'>
                Smart Business Report
            </div>
            <div style='font-size:11px;color:#334155;letter-spacing:.08em;text-transform:uppercase'>
                AI Forecasting Platform
            </div>
        </div>
        <hr style='border-color:#1E2530;margin:0 0 16px'>
        """, unsafe_allow_html=True)

        if st.session_state.user:
            u = st.session_state.user
            st.markdown(f"""
            <div style='background:#0D1117;border:1px solid #1E2530;border-radius:10px;
                        padding:12px 14px;margin-bottom:16px'>
                <div style='font-size:13px;font-weight:600;color:#E2E8F0'>{u.get("username","")}</div>
                <div style='font-size:11px;color:#475569;margin-top:2px'>{u.get("email","")}</div>
                <div style='margin-top:8px'>
                    <span class='tag' style='background:#1C1000;color:#F59E0B'>
                        {u.get("plan","free").upper()}
                    </span>
                </div>
            </div>
            """, unsafe_allow_html=True)

            pages = [
                ("📤", "upload",       "New Analysis"),
                ("📊", "results",      "Forecast Results"),
                ("💼", "intelligence", "Business Intelligence"),
                ("📥", "downloads",    "Download Reports"),
            ]

            for icon, pg, label in pages:
                active = "active" if st.session_state.page == pg else ""
                if st.button(f"{icon}  {label}", key=f"nav_{pg}",
                             use_container_width=True):
                    navigate(pg)

            st.markdown("<hr style='border-color:#1E2530;margin:16px 0'>", unsafe_allow_html=True)

            if st.button("🚪  Sign Out", use_container_width=True):
                for k in ["token","user","page","job_id","job_result"]:
                    st.session_state[k] = None
                st.session_state.page = "login"
                st.rerun()

        st.markdown("""
        <div style='position:absolute;bottom:20px;left:0;right:0;padding:0 16px;
                    font-size:11px;color:#1E2530;text-align:center'>
            SBR Platform v3.0 · JWT Secured
        </div>
        """, unsafe_allow_html=True)


# ──────────────────────────────────────────────
# PAGE: LOGIN / REGISTER
# ──────────────────────────────────────────────
def page_auth():
    col1, col2, col3 = st.columns([1, 1.2, 1])
    with col2:
        st.markdown("<div style='height:48px'></div>", unsafe_allow_html=True)
        st.markdown("""
        <div style='text-align:center;margin-bottom:32px'>
            <div style='font-size:48px;margin-bottom:12px'>📊</div>
            <div class='sbr-header' style='font-size:2rem;text-align:center'>
                Smart Business Report
            </div>
            <div style='color:#334155;font-size:14px;margin-top:6px'>
                AI-Powered Sales Forecasting Platform
            </div>
        </div>
        """, unsafe_allow_html=True)

        mode = st.session_state.auth_mode

        tab1, tab2 = st.tabs(["  Sign In  ", "  Create Account  "])

        with tab1:
            st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
            username = st.text_input("Username or Email", key="login_user", placeholder="ahmed")
            password = st.text_input("Password", type="password", key="login_pass", placeholder="••••••••")
            st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

            if st.button("Sign In →", use_container_width=True, key="do_login"):
                if not username or not password:
                    st.error("Please fill in all fields.")
                else:
                    with st.spinner("Authenticating…"):
                        r = api_post("/auth/login",
                                     data={"username": username, "password": password},
                                     public=True)
                    if r and r.status_code == 200:
                        token = r.json()["access_token"]
                        st.session_state.token = token
                        me = api_get("/auth/me")
                        if me and me.status_code == 200:
                            st.session_state.user = me.json()
                        st.session_state.page = "upload"
                        st.success("Welcome back!")
                        time.sleep(0.5)
                        st.rerun()
                    elif r:
                        st.error(f"❌ {r.json().get('detail', 'Login failed')}")

        with tab2:
            st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
            reg_user  = st.text_input("Username",  key="reg_user",  placeholder="ahmed")
            reg_email = st.text_input("Email",     key="reg_email", placeholder="ahmed@shop.pk")
            reg_pass  = st.text_input("Password",  key="reg_pass",  type="password", placeholder="min. 8 characters")
            st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

            if st.button("Create Account →", use_container_width=True, key="do_register"):
                if not reg_user or not reg_email or not reg_pass:
                    st.error("Please fill in all fields.")
                elif len(reg_pass) < 8:
                    st.error("Password must be at least 8 characters.")
                else:
                    with st.spinner("Creating account…"):
                        r = api_post("/auth/register",
                                     json={"username": reg_user, "email": reg_email, "password": reg_pass},
                                     public=True)
                    if r and r.status_code == 201:
                        st.success("✅ Account created! Sign in now.")
                    elif r:
                        st.error(f"❌ {r.json().get('detail', 'Registration failed')}")

        st.markdown("""
        <div style='text-align:center;margin-top:24px;font-size:12px;color:#1E2530'>
            🔒 Secured with JWT · Data encrypted at rest
        </div>
        """, unsafe_allow_html=True)


# ──────────────────────────────────────────────
# PAGE: UPLOAD & CONFIGURE
# ──────────────────────────────────────────────
def page_upload():
    st.markdown("""
    <div class='sbr-header'>New Analysis</div>
    <div class='sbr-subheader'>Upload your sales data and configure the forecast</div>
    <hr class='gold-line'>
    """, unsafe_allow_html=True)

    col_upload, col_config = st.columns([1.2, 1], gap="large")

    with col_upload:
        st.markdown("<div class='sbr-label'>Sales File</div>", unsafe_allow_html=True)
        uploaded = st.file_uploader(
            "Drop your CSV or Excel file here",
            type=["csv", "xlsx"],
            label_visibility="collapsed"
        )

        st.markdown("""
        <div class='sbr-card' style='margin-top:12px'>
            <div class='sbr-label'>Required Format</div>
            <div style='font-size:12px;color:#475569;line-height:1.8;font-family:"DM Mono",monospace;margin-top:8px'>
                Date, ProductA, PriceA, CostA<br>
                Date, ProductB, PriceB, CostB<br>
                <span style='color:#334155'>…one row per day, sorted oldest → newest</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
        client_name = st.text_input(
            "Client / Project Name",
            placeholder="e.g. Ahmed Traders",
            help="Used to organise output files"
        )

    with col_config:
        st.markdown("<div class='sbr-label'>Configuration</div>", unsafe_allow_html=True)

        COUNTRIES = {
            "": "No holidays",
            "PK": "🇵🇰 Pakistan",
            "US": "🇺🇸 United States",
            "GB": "🇬🇧 United Kingdom",
            "IN": "🇮🇳 India",
            "AE": "🇦🇪 UAE",
            "SA": "🇸🇦 Saudi Arabia",
            "DE": "🇩🇪 Germany",
            "FR": "🇫🇷 France",
            "CA": "🇨🇦 Canada",
            "AU": "🇦🇺 Australia",
        }
        country_code = st.selectbox(
            "Country (Public Holidays)",
            options=list(COUNTRIES.keys()),
            format_func=lambda x: COUNTRIES[x],
        )

        trends_kw = st.text_input(
            "Google Trends Keywords",
            placeholder="sugar, rice, cooking oil  (one per product)",
            help="Comma-separated. Leave blank to skip."
        )

        st.markdown("<div style='height:4px'></div>", unsafe_allow_html=True)

        col_a, col_b = st.columns(2)
        with col_a:
            enable_shap     = st.toggle("SHAP Explainability", value=True)
            enable_accuracy = st.toggle("Backtest Accuracy",   value=True)
        with col_b:
            force_retrain   = st.toggle("Force Retrain",       value=False)

        st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

        u = st.session_state.user or {}
        plan = u.get("plan", "free")
        limits = {"free": 2, "starter": 10, "growth": 30, "pro": "∞"}
        st.markdown(f"""
        <div class='sbr-card' style='padding:14px 16px'>
            <div class='sbr-label'>Your Plan</div>
            <div style='display:flex;align-items:center;justify-content:space-between;margin-top:8px'>
                <span class='tag' style='background:#1C1000;color:#F59E0B;font-size:12px'>
                    {plan.upper()}
                </span>
                <span style='font-size:12px;color:#475569'>
                    Up to <b style='color:#E2E8F0'>{limits.get(plan,"2")}</b> products
                </span>
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<hr class='gold-line'>", unsafe_allow_html=True)

    ready = uploaded and client_name.strip()
    if not ready:
        st.markdown("""
        <div style='text-align:center;color:#334155;font-size:13px;padding:8px'>
            Upload a file and enter a client name to continue
        </div>
        """, unsafe_allow_html=True)

    col_btn = st.columns([2, 1, 2])[1]
    with col_btn:
        run = st.button("🚀  Run Analysis", use_container_width=True, disabled=not ready)

    if run and ready:
        with st.spinner("Submitting job…"):
            files = {"file": (uploaded.name, uploaded.getvalue(),
                              "text/csv" if uploaded.name.endswith(".csv")
                              else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
            data  = {
                "client_name":     client_name.strip(),
                "country_code":    country_code,
                "trends_keywords": trends_kw,
                "enable_shap":     str(enable_shap).lower(),
                "enable_accuracy": str(enable_accuracy).lower(),
                "force_retrain":   str(force_retrain).lower(),
            }
            r = api_post("/analyze", data=data, files=files)

        if r and r.status_code == 202:
            st.session_state.job_id     = r.json()["job_id"]
            st.session_state.job_result = None
            st.session_state.page       = "progress"
            st.rerun()
        elif r:
            err = r.json()
            st.error(f"❌ {err.get('detail', err)}")


# ──────────────────────────────────────────────
# PAGE: PROGRESS
# ──────────────────────────────────────────────
def page_progress():
    job_id = st.session_state.job_id

    st.markdown("""
    <div class='sbr-header'>Analysis Running</div>
    <div class='sbr-subheader'>Training models & generating forecasts</div>
    <hr class='gold-line'>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown(f"""
        <div class='sbr-card' style='text-align:center;padding:32px'>
            <div style='font-size:48px;margin-bottom:16px'>⚙️</div>
            <div style='font-size:15px;font-weight:600;color:#E2E8F0;margin-bottom:8px'>
                Job ID
            </div>
            <div style='font-family:"DM Mono",monospace;font-size:18px;color:#F59E0B;
                        background:#1C1000;padding:8px 20px;border-radius:8px;
                        display:inline-block;margin-bottom:24px'>
                {job_id}
            </div>
            <div style='color:#475569;font-size:13px;margin-bottom:8px'>
                This usually takes 3–10 minutes depending on the number of products.
            </div>
        </div>
        """, unsafe_allow_html=True)

        steps = [
            "Loading & validating data",
            "Engineering features (lags, Fourier, STL)",
            "Training XGBoost + LightGBM + CatBoost",
            "Running backtest accuracy check",
            "Generating SHAP explainability",
            "Building PDF & Excel reports",
        ]

        placeholder = st.empty()
        poll_count = st.session_state.get("poll_count", 0)
        step_idx = min(poll_count, len(steps) - 1)
        fake_pct = min(10 + poll_count * 12, 90)

        with placeholder.container():
            st.progress(fake_pct / 100)
            st.markdown(f"""
            <div style='display:flex;align-items:center;justify-content:center;
                        gap:8px;margin:12px 0;font-size:13px;color:#94A3B8'>
                <span class='pulse'></span>
                {steps[step_idx]}…
            </div>
            """, unsafe_allow_html=True)

            for i, step in enumerate(steps):
                icon = "✅" if i < step_idx else ("🔄" if i == step_idx else "⏳")
                color = "#10B981" if i < step_idx else ("#F59E0B" if i == step_idx else "#334155")
                st.markdown(f"""
                <div style='display:flex;align-items:center;gap:10px;
                            padding:8px 0;border-bottom:1px solid #1E2530;
                            font-size:13px;color:{color}'>
                    <span>{icon}</span> {step}
                </div>
                """, unsafe_allow_html=True)

        time.sleep(8)
        r = api_get(f"/jobs/{job_id}")

        if r:
            if r.status_code == 200:
                st.session_state.job_result = r.json()
                st.session_state.page       = "results"
                st.session_state.pop("poll_count", None)
                st.rerun()
            elif r.status_code == 202:
                st.session_state.poll_count = poll_count + 1
                st.rerun()
            elif r.status_code == 500:
                err = r.json().get("error", "Unknown error")
                st.error(f"❌ Pipeline failed:\n```\n{err}\n```")
                if st.button("← Try Again"):
                    navigate("upload")


# ──────────────────────────────────────────────
# RESULTS HELPERS
# ──────────────────────────────────────────────
def render_metric(label, value, suffix="", color="#E2E8F0"):
    st.markdown(f"""
    <div class='sbr-metric-card'>
        <div class='sbr-label'>{label}</div>
        <div class='sbr-value' style='color:{color}'>{value}<span style='font-size:14px;color:#475569'>{suffix}</span></div>
    </div>
    """, unsafe_allow_html=True)

def render_grade_badge(grade, label=""):
    fg, bg = grade_color(grade)
    st.markdown(f"""
    <div style='display:inline-flex;align-items:center;gap:8px;'>
        <span class='grade-badge' style='background:{bg};color:{fg};border:1px solid {fg}44'>
            {grade}
        </span>
        <span style='font-size:12px;color:#64748B'>{label}</span>
    </div>
    """, unsafe_allow_html=True)

def render_recs(recs):
    if isinstance(recs, str):
        recs = recs.split(" | ")
    for r in recs:
        color = "#10B981" if "✅" in r or "🚀" in r else \
                "#EF4444" if "❌" in r or "🔻" in r else \
                "#F59E0B"
        st.markdown(f"""
        <div style='background:{color}11;border-left:3px solid {color};
                    padding:8px 14px;border-radius:0 8px 8px 0;
                    margin:4px 0;font-size:13px;color:#E2E8F0'>
            {r}
        </div>
        """, unsafe_allow_html=True)

def forecast_chart(product, predictions, history_tail=None):
    fig = go.Figure()

    days = [f"Day {i+1}" for i in range(len(predictions))]

    if history_tail:
        hist_days = [f"H-{len(history_tail)-i}" for i in range(len(history_tail))]
        fig.add_trace(go.Scatter(
            x=hist_days, y=history_tail,
            mode="lines",
            name="Recent History",
            line=dict(color="#475569", width=1.5, dash="dot"),
        ))

    fig.add_trace(go.Scatter(
        x=days, y=predictions,
        mode="lines+markers",
        name="Forecast",
        line=dict(color="#F59E0B", width=2.5),
        marker=dict(size=7, color="#F59E0B", symbol="circle",
                    line=dict(color="#07090F", width=2)),
        fill="tozeroy",
        fillcolor="rgba(245,158,11,0.07)",
    ))

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="DM Sans", color="#64748B", size=12),
        margin=dict(l=0, r=0, t=10, b=0),
        legend=dict(
            bgcolor="rgba(13,17,23,0.8)",
            bordercolor="#1E2530",
            borderwidth=1,
            font=dict(size=11),
        ),
        xaxis=dict(
            showgrid=False,
            showline=True,
            linecolor="#1E2530",
            tickfont=dict(size=11),
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor="#1E2530",
            showline=False,
            tickfont=dict(size=11),
        ),
        hovermode="x unified",
        hoverlabel=dict(
            bgcolor="#0D1117",
            bordercolor="#F59E0B",
            font=dict(color="#E2E8F0", size=12),
        ),
    )
    return fig

def accuracy_chart(products, mapes):
    colors = ["#10B981" if m < 10 else "#F59E0B" if m < 20 else "#EF4444" for m in mapes]
    fig = go.Figure(go.Bar(
        x=products, y=mapes,
        marker_color=colors,
        marker_line_color="rgba(0,0,0,0)",
        text=[f"{m}%" for m in mapes],
        textposition="outside",
        textfont=dict(color="#94A3B8", size=11),
    ))
    fig.add_hline(y=10, line_dash="dot", line_color="#10B981",
                  annotation_text="Excellent <10%", annotation_font_color="#10B981",
                  annotation_font_size=10)
    fig.add_hline(y=20, line_dash="dot", line_color="#F59E0B",
                  annotation_text="Acceptable <20%", annotation_font_color="#F59E0B",
                  annotation_font_size=10)
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="DM Sans", color="#64748B", size=12),
        margin=dict(l=0, r=0, t=10, b=0),
        xaxis=dict(showgrid=False, linecolor="#1E2530", tickfont=dict(size=11)),
        yaxis=dict(showgrid=True, gridcolor="#1E2530", title="MAPE %",
                   tickfont=dict(size=11), title_font=dict(size=11)),
        showlegend=False,
    )
    return fig


# ──────────────────────────────────────────────
# PAGE: RESULTS
# ──────────────────────────────────────────────
def page_results():
    result = st.session_state.job_result
    if not result:
        st.info("No results yet. Run an analysis first.")
        if st.button("← New Analysis"):
            navigate("upload")
        return

    report = result.get("report", [])
    if not report:
        st.warning("No product data in result.")
        return

    products  = [r["Product"] for r in report]
    n_products = len(products)

    st.markdown(f"""
    <div class='sbr-header'>Forecast Results</div>
    <div class='sbr-subheader'>
        {n_products} product{"s" if n_products != 1 else ""} analysed ·
        Job {result.get("job_id","")} ·
        {result.get("timestamp","")[:10]}
    </div>
    <hr class='gold-line'>
    """, unsafe_allow_html=True)

    # ── Summary strip ──
    avg_growth  = round(sum(r.get("Growth_%",0)     for r in report) / n_products, 1)
    avg_mape    = round(sum(r.get("MAPE_%",0)        for r in report) / n_products, 1)
    total_profit= round(sum(r.get("Profit",0)        for r in report), 2)
    high_demand = sum(1 for r in report if r.get("Demand_Level") == "High")

    c1, c2, c3, c4 = st.columns(4)
    with c1: render_metric("Products Analysed", n_products)
    with c2: render_metric("Avg Growth", avg_growth, "%",
                           "#10B981" if avg_growth >= 0 else "#EF4444")
    with c3: render_metric("Avg MAPE", avg_mape, "%",
                           "#10B981" if avg_mape < 10 else "#F59E0B" if avg_mape < 20 else "#EF4444")
    with c4: render_metric("Total Profit", f"{total_profit:,}", "",
                           "#10B981" if total_profit >= 0 else "#EF4444")

    st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)

    # ── Accuracy overview chart ──
    with st.expander("📈  Forecast Accuracy Overview", expanded=True):
        mapes = [r.get("MAPE_%", 0) for r in report]
        st.plotly_chart(accuracy_chart(products, mapes),
                        use_container_width=True, config={"displayModeBar": False})

    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

    # ── Per-product tabs ──
    st.markdown("<div class='sbr-label' style='margin-bottom:8px'>Per-Product Detail</div>",
                unsafe_allow_html=True)

    tabs = st.tabs([f"  {r['Product']}  " for r in report])

    for tab, row in zip(tabs, report):
        with tab:
            product = row["Product"]

            # Header row
            grade  = row.get("Backtest_Grade", row.get("Grade", "?"))
            gl, gb = grade_color(grade)
            dec    = row.get("Decision", "")
            ds     = decision_style(dec)[0]
            risk   = row.get("Risk_Level", "")
            rc     = risk_color(risk)

            st.markdown(f"""
            <div style='display:flex;align-items:center;gap:10px;margin-bottom:16px;flex-wrap:wrap'>
                <span class='grade-badge' style='background:{gb};color:{gl};border:1px solid {gl}44;font-size:14px'>
                    {grade}
                </span>
                <span class='decision-badge' style='{ds}'>
                    {dec}
                </span>
                <span style='font-size:13px;color:{rc};font-weight:500'>
                    <span class='risk-dot' style='background:{rc}'></span>{risk}
                </span>
            </div>
            """, unsafe_allow_html=True)

            # Metrics row
            m1, m2, m3, m4, m5 = st.columns(5)
            with m1: render_metric("Predicted Demand", row.get("Predicted_Demand", "—"))
            with m2: render_metric("Growth", f"{row.get('Growth_%',0)}",  "%",
                                   "#10B981" if row.get("Growth_%",0) >= 0 else "#EF4444")
            with m3: render_metric("MAPE",   f"{row.get('MAPE_%',0)}",    "%",
                                   "#10B981" if row.get("MAPE_%",0) < 10 else "#F59E0B")
            with m4: render_metric("Confidence", row.get("Confidence_Score", "—"))
            with m5: render_metric("Profit",     f"{row.get('Profit',0):,}", "",
                                   "#10B981" if row.get("Profit", 0) >= 0 else "#EF4444")

            st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

            col_chart, col_info = st.columns([1.6, 1], gap="large")

            with col_chart:
                st.markdown("<div class='sbr-label'>7-Day Forecast</div>",
                            unsafe_allow_html=True)
                preds = row.get("Future_Preds") or []
                if preds:
                    fig = forecast_chart(product, preds)
                    st.plotly_chart(fig, use_container_width=True,
                                    config={"displayModeBar": False})
                else:
                    st.markdown("""
                    <div style='background:#0D1117;border:1px solid #1E2530;
                                border-radius:10px;padding:40px;text-align:center;
                                color:#334155;font-size:13px'>
                        Forecast chart not available
                    </div>
                    """, unsafe_allow_html=True)

            with col_info:
                # Accuracy metrics
                st.markdown("<div class='sbr-label'>Accuracy Metrics</div>",
                            unsafe_allow_html=True)
                metrics = [
                    ("MAE",    row.get("MAE",   "—"), ""),
                    ("RMSE",   row.get("RMSE",  "—"), ""),
                    ("MAPE",   row.get("MAPE_%","—"), "%"),
                    ("WAPE",   row.get("WAPE_%","—"), "%"),
                    ("R²",     row.get("R2",    "—"), ""),
                ]
                for lbl, val, suf in metrics:
                    st.markdown(f"""
                    <div style='display:flex;justify-content:space-between;
                                padding:6px 0;border-bottom:1px solid #1E2530;
                                font-size:13px'>
                        <span style='color:#64748B'>{lbl}</span>
                        <span style='color:#E2E8F0;font-family:"DM Mono",monospace;
                                     font-weight:500'>{val}{suf}</span>
                    </div>
                    """, unsafe_allow_html=True)

                st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
                st.markdown("<div class='sbr-label'>Recommendations</div>",
                            unsafe_allow_html=True)
                recs = row.get("All_Recommendations") or row.get("Recommendation", "")
                render_recs(recs)

            # Price & Reorder expandable
            with st.expander("💰  Pricing & Inventory Details"):
                pa, pb, pc, pd_ = st.columns(4)
                with pa: render_metric("Current Price",  row.get("Current_Price",  "—"))
                with pb: render_metric("Optimal Price",  row.get("Optimal_Price",  "—"))
                with pc: render_metric("Elasticity",     row.get("Price_Elasticity","—"))
                with pd_:render_metric("Profit Margin",  row.get("Profit_Margin_%","—"), "%")

                st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
                rp = row.get("Reorder") or {}
                if rp:
                    r1, r2, r3, r4 = st.columns(4)
                    with r1: render_metric("Daily Demand",    rp.get("Daily_Demand",   "—"))
                    with r2: render_metric("Safety Stock",    rp.get("Safety_Stock",   "—"))
                    with r3: render_metric("Reorder Point",   rp.get("Reorder_Point",  "—"))
                    with r4: render_metric("Recommended Order",rp.get("Recommended_Order","—"))

            # Top drivers
            drivers = row.get("Top_Drivers", "")
            if drivers:
                st.markdown(f"""
                <div class='sbr-card' style='margin-top:8px'>
                    <div class='sbr-label'>Top Forecast Drivers</div>
                    <div style='font-size:13px;color:#94A3B8;margin-top:6px'>{drivers}</div>
                </div>
                """, unsafe_allow_html=True)


# ──────────────────────────────────────────────
# PAGE: BUSINESS INTELLIGENCE
# ──────────────────────────────────────────────
def page_intelligence():
    result = st.session_state.job_result
    if not result:
        st.info("Run an analysis first to see business intelligence.")
        if st.button("← New Analysis"):
            navigate("upload")
        return

    report = result.get("report", [])

    st.markdown("""
    <div class='sbr-header'>Business Intelligence</div>
    <div class='sbr-subheader'>Strategic overview across all products</div>
    <hr class='gold-line'>
    """, unsafe_allow_html=True)

    # ── Decision matrix ──
    decisions = {}
    for r in report:
        d = r.get("Decision", "OTHER")
        decisions[d] = decisions.get(d, []) + [r["Product"]]

    st.markdown("<div class='sbr-label' style='margin-bottom:10px'>Decision Matrix</div>",
                unsafe_allow_html=True)

    dec_cols = st.columns(4)
    for col, (dec, color, icon) in zip(dec_cols, [
        ("RESTOCK MORE",    "#10B981", "📦"),
        ("MAINTAIN",        "#F59E0B", "✅"),
        ("OPTIMIZE",        "#60A5FA", "⚙️"),
        ("STOP / DISCOUNT", "#EF4444", "📉"),
    ]):
        prods = decisions.get(dec, [])
        with col:
            st.markdown(f"""
            <div class='sbr-card' style='border-color:{color}33;text-align:center'>
                <div style='font-size:24px;margin-bottom:8px'>{icon}</div>
                <div style='font-size:20px;font-weight:700;color:{color};
                            font-family:"DM Mono",monospace'>{len(prods)}</div>
                <div style='font-size:11px;color:{color};font-weight:600;
                            letter-spacing:.05em;margin:4px 0 10px'>{dec}</div>
                <div style='font-size:11px;color:#475569'>
                    {", ".join(prods) if prods else "—"}
                </div>
            </div>
            """, unsafe_allow_html=True)

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

    # ── Risk overview ──
    st.markdown("<div class='sbr-label' style='margin-bottom:10px'>Risk Heatmap</div>",
                unsafe_allow_html=True)

    risk_data = [(r["Product"], r.get("Risk_Level",""), r.get("Confidence_Score",0),
                  r.get("Growth_%",0), r.get("MAPE_%",0)) for r in report]

    risk_data.sort(key=lambda x: {"HIGH RISK":0,"MEDIUM RISK":1,"LOW RISK":2}.get(x[1],3))

    for prod, risk, conf, growth, mape in risk_data:
        rc = risk_color(risk)
        bar_pct = min(abs(growth), 100)
        bar_color = "#10B981" if growth >= 0 else "#EF4444"
        st.markdown(f"""
        <div class='sbr-card' style='padding:12px 16px;margin-bottom:6px'>
            <div style='display:flex;align-items:center;gap:12px;flex-wrap:wrap'>
                <div style='width:120px;font-size:13px;font-weight:600;color:#E2E8F0'>{prod}</div>
                <div style='flex:1;min-width:100px'>
                    <div style='background:#1E2530;border-radius:3px;height:4px;overflow:hidden'>
                        <div style='background:{bar_color};width:{bar_pct}%;height:4px;border-radius:3px'></div>
                    </div>
                    <div style='font-size:10px;color:{bar_color};margin-top:3px'>
                        Growth: {growth:+}%
                    </div>
                </div>
                <span style='font-size:11px;color:{rc};font-weight:600;
                             background:{rc}11;padding:3px 10px;border-radius:99px;
                             border:1px solid {rc}33'>{risk}</span>
                <div style='font-size:12px;color:#64748B;min-width:90px;text-align:right'>
                    Confidence: <b style='color:#E2E8F0'>{conf}</b>
                </div>
                <div style='font-size:12px;color:#64748B;min-width:70px;text-align:right'>
                    MAPE: <b style='color:#E2E8F0'>{mape}%</b>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

    # ── Reorder priority table ──
    st.markdown("<div class='sbr-label' style='margin-bottom:10px'>Reorder Priority Queue</div>",
                unsafe_allow_html=True)

    reorder_rows = [r for r in report if r.get("Reorder")]
    if reorder_rows:
        for row in reorder_rows:
            rp = row["Reorder"]
            qty = rp.get("Recommended_Order", 0)
            color = "#EF4444" if qty > 50 else "#F59E0B" if qty > 20 else "#10B981"
            st.markdown(f"""
            <div class='sbr-card' style='padding:12px 16px;margin-bottom:6px;
                                         border-color:{color}22'>
                <div style='display:flex;align-items:center;gap:16px;flex-wrap:wrap'>
                    <div style='width:130px;font-size:13px;font-weight:600;color:#E2E8F0'>
                        {row["Product"]}
                    </div>
                    <div style='font-size:12px;color:#64748B'>
                        Daily demand: <b style='color:#E2E8F0'>{rp.get("Daily_Demand","—")}</b>
                    </div>
                    <div style='font-size:12px;color:#64748B'>
                        Safety stock: <b style='color:#E2E8F0'>{rp.get("Safety_Stock","—")}</b>
                    </div>
                    <div style='font-size:12px;color:#64748B'>
                        Reorder point: <b style='color:#E2E8F0'>{rp.get("Reorder_Point","—")}</b>
                    </div>
                    <div style='margin-left:auto;font-size:15px;font-weight:700;
                                color:{color};font-family:"DM Mono",monospace;
                                background:{color}11;padding:4px 16px;border-radius:8px;
                                border:1px solid {color}33'>
                        Order {qty} units
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div style='color:#334155;font-size:13px;text-align:center;padding:20px'>
            No reorder data available in this result.
        </div>
        """, unsafe_allow_html=True)

    # ── Profit vs Growth scatter ──
    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)
    st.markdown("<div class='sbr-label' style='margin-bottom:10px'>Profit vs Growth</div>",
                unsafe_allow_html=True)

    prods   = [r["Product"]    for r in report]
    profits = [r.get("Profit", 0)    for r in report]
    growths = [r.get("Growth_%", 0)  for r in report]
    mapes   = [r.get("MAPE_%",  10)  for r in report]
    colors  = ["#10B981" if p >= 0 else "#EF4444" for p in profits]

    fig = go.Figure(go.Scatter(
        x=growths, y=profits,
        mode="markers+text",
        text=prods,
        textposition="top center",
        textfont=dict(size=10, color="#64748B"),
        marker=dict(
            size=[max(12, min(m*2, 40)) for m in mapes],
            color=colors,
            opacity=0.8,
            line=dict(color="#07090F", width=2),
        ),
        hovertemplate="<b>%{text}</b><br>Growth: %{x}%<br>Profit: %{y}<extra></extra>",
    ))
    fig.add_vline(x=0, line_dash="dot", line_color="#1E2530")
    fig.add_hline(y=0, line_dash="dot", line_color="#1E2530")
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="DM Sans", color="#64748B", size=12),
        margin=dict(l=0, r=0, t=10, b=0),
        height=320,
        xaxis=dict(title="Growth %", showgrid=True, gridcolor="#1E2530",
                   linecolor="#1E2530", zeroline=False),
        yaxis=dict(title="Profit",   showgrid=True, gridcolor="#1E2530",
                   linecolor="#1E2530", zeroline=False),
        hoverlabel=dict(bgcolor="#0D1117", bordercolor="#F59E0B",
                        font=dict(color="#E2E8F0")),
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


# ──────────────────────────────────────────────
# PAGE: DOWNLOADS
# ──────────────────────────────────────────────
def page_downloads():
    result = st.session_state.job_result
    if not result:
        st.info("Run an analysis first to download reports.")
        if st.button("← New Analysis"):
            navigate("upload")
        return

    files = result.get("files", {})

    st.markdown("""
    <div class='sbr-header'>Download Reports</div>
    <div class='sbr-subheader'>Your generated reports are ready</div>
    <hr class='gold-line'>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1,2,1])
    with col2:
        st.markdown(f"""
        <div class='sbr-card' style='text-align:center;padding:24px'>
            <div style='font-size:13px;color:#475569;margin-bottom:16px'>
                Analysis completed ·
                {result.get("products_analyzed","?")} products ·
                {result.get("timestamp","")[:10]}
            </div>
        </div>
        """, unsafe_allow_html=True)

        for label, icon, endpoint, path_key, mime in [
            ("PDF Report",   "📄", "/download/pdf",   "pdf",   "application/pdf"),
            ("Excel Report", "📊", "/download/excel", "excel",
             "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        ]:
            path = files.get(path_key, "")
            st.markdown(f"""
            <div class='sbr-card' style='display:flex;align-items:center;
                                         justify-content:space-between;padding:20px 24px;
                                         margin-bottom:10px'>
                <div style='display:flex;align-items:center;gap:14px'>
                    <span style='font-size:28px'>{icon}</span>
                    <div>
                        <div style='font-size:14px;font-weight:600;color:#E2E8F0'>{label}</div>
                        <div style='font-size:11px;color:#334155;margin-top:2px;
                                    font-family:"DM Mono",monospace'>{path.split("/")[-1] if path else "—"}</div>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

            if path:
                # Job-scoped download: the server resolves the real path
                # from the job's own stored result, so we send job_id
                # rather than a raw filesystem path (see api.py).
                r = api_get(f"{endpoint}?job_id={result.get('job_id', '')}")
                if r and r.status_code == 200:
                    st.download_button(
                        label=f"⬇  Download {label}",
                        data=r.content,
                        file_name=path.split("/")[-1],
                        mime=mime,
                        use_container_width=True,
                        key=f"dl_{path_key}"
                    )
            st.markdown("<div style='height:4px'></div>", unsafe_allow_html=True)

        # Past jobs
        st.markdown("<hr class='gold-line'>", unsafe_allow_html=True)
        st.markdown("<div class='sbr-label' style='margin-bottom:10px'>Your Past Jobs</div>",
                    unsafe_allow_html=True)

        jobs_r = api_get("/jobs")
        if jobs_r and jobs_r.status_code == 200:
            jobs_list = jobs_r.json()
            if jobs_list:
                for job in jobs_list[:10]:
                    status = job.get("status","")
                    sc = {"done":"#10B981","running":"#F59E0B","failed":"#EF4444",
                          "queued":"#60A5FA"}.get(status,"#64748B")
                    st.markdown(f"""
                    <div style='display:flex;align-items:center;justify-content:space-between;
                                padding:9px 0;border-bottom:1px solid #1E2530;font-size:12px'>
                        <span style='font-family:"DM Mono",monospace;color:#64748B'>
                            {job.get("id","")}</span>
                        <span style='color:#94A3B8'>{job.get("client","")}</span>
                        <span style='color:#475569'>{(job.get("created_at","")[:10])}</span>
                        <span style='color:{sc};font-weight:600'>{status.upper()}</span>
                        {"<button onclick=''>Load</button>" if status=="done" else ""}
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.markdown("<div style='color:#334155;font-size:13px'>No past jobs found.</div>",
                            unsafe_allow_html=True)


# ──────────────────────────────────────────────
# ROUTER
# ──────────────────────────────────────────────
def main():
    render_sidebar()

    if not st.session_state.token:
        page_auth()
        return

    page = st.session_state.page or "upload"

    if   page == "upload":       page_upload()
    elif page == "progress":     page_progress()
    elif page == "results":      page_results()
    elif page == "intelligence": page_intelligence()
    elif page == "downloads":    page_downloads()
    else:                        page_upload()


if __name__ == "__main__":
    main()
