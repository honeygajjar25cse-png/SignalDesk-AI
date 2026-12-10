import feedparser
import os
import hashlib
import json
from urllib.parse import quote, urlparse
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timezone

from signaldesk_engine import (
    initialize_database, save_forecast, load_forecasts,
    save_evidence, load_evidence, delete_evidence, clear_evidence,
    screen_news_articles, calculate_return_metrics,
    load_portfolio, save_portfolio, is_valid_source_url, is_valid_ticker,
)
from signaldesk_reports import generate_research_pdf
from signaldesk_ai import (
    AIProviderError, is_ai_configured,
    generate_research_brief, generate_news_review, run_multi_agent_debate,
)
from signaldesk_data import profile_dataset, prepare_market_dataset
from signaldesk_competition import (
    CompetitionDataError, infer_price_columns, prepare_anonymised_prices,
    evaluate_and_forecast, rule_based_debate,
)
from signaldesk_guardrails import detect_prompt_injection, verify_citations, screen_feed_items, audit_agent_citations
from signaldesk_portfolio import assess_trade, portfolio_performance, stress_test

initialize_database()

# Competition mode is fail-closed by default: market facts must come from
# the organiser-provided anonymised dataset, never external market feeds.
COMPETITION_MODE = os.environ.get("SIGNALDESK_COMPETITION_MODE", "true").strip().lower() not in {"0", "false", "off"}

# ----------------------------------------
# PAGE CONFIGURATION
# -----------------------------------------

st.set_page_config(
    page_title="SignalDesk AI | Research Terminal",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Visible keyboard focus, larger control targets and reduced-motion support.
st.markdown("""
<style>
:focus-visible { outline: 3px solid #075fc7 !important; outline-offset: 3px !important; }
.stButton > button, [role="button"], input, textarea, select { min-height: 42px; }
a { text-decoration: underline; text-underline-offset: 2px; }
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
</style>
""", unsafe_allow_html=True)

# -----------------------------------------
# SESSION STATE
# -----------------------------------------

if "watchlist" not in st.session_state:
    st.session_state.watchlist = [] if COMPETITION_MODE else ["RELIANCE.NS", "TCS.NS", "INFY.NS"]

if "selected_stock" not in st.session_state:
    st.session_state.selected_stock = ""

if "active_page" not in st.session_state:
    st.session_state.active_page = "Competition Desk" if COMPETITION_MODE else "Dashboard"

if "page_navigation" not in st.session_state:
    st.session_state.page_navigation = st.session_state.active_page

if COMPETITION_MODE:
    st.session_state.active_page = "Competition Desk"
    st.session_state.page_navigation = "Competition Desk"

# Restore the paper portfolio from SQLite once per browser session.
if "paper_cash" not in st.session_state:
    _portfolio_state = load_portfolio()
    st.session_state.paper_cash = _portfolio_state["cash"]
    st.session_state.paper_positions = _portfolio_state["positions"]
    st.session_state.paper_transactions = _portfolio_state["transactions"]

# -----------------------------------------
# CUSTOM DESIGN
# -----------------------------------------

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Space+Grotesk:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
}

.stApp {
    background:
        radial-gradient(ellipse at 15% 0%, rgba(45, 85, 180, 0.18), transparent 35%),
        radial-gradient(ellipse at 90% 10%, rgba(120, 65, 200, 0.13), transparent 30%),
        #080d19;
    color: #edf2ff;
}

header[data-testid="stHeader"] {
    background: transparent;
}

.block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
    max-width: 1450px;
}

section[data-testid="stSidebar"] {
    background: #0c1323;
    border-right: 1px solid #1c2940;
}

section[data-testid="stSidebar"] * {
    color: #dce6fa;
}

.brand {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 25px;
    font-weight: 800;
    letter-spacing: -1px;
    color: #ffffff;
}

.brand span {
    color: #65a5ff;
}

.brand-sub {
    color: #8293b2;
    font-size: 11px;
    letter-spacing: 3px;
    margin-top: -5px;
}

.hero {
    background:
        radial-gradient(circle at 85% 20%, rgba(100, 125, 255, .25), transparent 30%),
        linear-gradient(120deg, #121f39, #15152d 65%, #211638);
    border: 1px solid #34466d;
    border-radius: 24px;
    padding: 35px;
    margin-bottom: 25px;
    position: relative;
    overflow: hidden;
}

.hero-kicker {
    color: #83b7ff;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 3px;
    text-transform: uppercase;
}

.hero h1 {
    font-family: 'Space Grotesk', sans-serif;
    color: white;
    font-size: clamp(30px, 4vw, 48px);
    line-height: 1.1;
    margin: 12px 0;
}

.hero p {
    color: #b4c2dc;
    font-size: 15px;
    max-width: 650px;
    line-height: 1.7;
}

.hero-orb {
    position: absolute;
    right: 7%;
    top: 15%;
    width: 180px;
    height: 180px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(91, 153, 255, .35), rgba(91, 153, 255, .02) 70%);
    border: 1px solid rgba(125, 166, 255, .18);
    box-shadow: 0 0 70px rgba(76, 130, 255, .18);
}

.section-heading {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 21px;
    font-weight: 700;
    color: #f2f6ff;
    margin: 22px 0 12px 0;
}

.mini-label {
    color: #8194b6;
    font-size: 11px;
    letter-spacing: 2px;
    font-weight: 700;
    text-transform: uppercase;
}

.metric-card {
    background: linear-gradient(145deg, #121d31, #101727);
    border: 1px solid #263653;
    border-radius: 17px;
    padding: 19px;
    min-height: 125px;
}

.metric-name {
    color: #93a5c5;
    font-size: 12px;
    font-weight: 600;
}

.metric-value {
    color: #f4f7ff;
    font-family: 'Space Grotesk', sans-serif;
    font-size: 25px;
    font-weight: 700;
    margin-top: 10px;
}

.metric-change {
    font-size: 12px;
    margin-top: 5px;
}

.positive { color: #39d6a0; }
.negative { color: #ff7185; }
.neutral { color: #a7b5cc; }

.panel {
    background: #101a2b;
    border: 1px solid #263653;
    border-radius: 18px;
    padding: 20px;
    margin-bottom: 15px;
}

.panel-title {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 17px;
    font-weight: 700;
    color: #f3f6ff;
    margin-bottom: 5px;
}

.panel-subtitle {
    color: #8395b4;
    font-size: 12px;
}

.stock-chip {
    background: #172641;
    border: 1px solid #2a4166;
    border-radius: 12px;
    padding: 13px;
    margin-bottom: 9px;
}

.stock-symbol {
    font-weight: 700;
    color: #eaf1ff;
}

.stock-note {
    font-size: 11px;
    color: #879bbc;
}

.stButton > button {
    background: linear-gradient(100deg, #347cf6, #7655e8);
    color: white !important;
    border: none;
    border-radius: 11px;
    font-weight: 700;
    min-height: 42px;
    transition: .2s ease;
}

.stButton > button:hover {
    border: 1px solid #91baff;
    box-shadow: 0 0 20px rgba(73, 130, 255, .3);
    transform: translateY(-1px);
}

.stTextInput input {
    background: #111d31 !important;
    color: white !important;
    border: 1px solid #304463 !important;
    border-radius: 10px !important;
}

div[data-baseweb="select"] > div {
    background: #111d31;
    border-color: #304463;
}

.stTabs [data-baseweb="tab"] {
    color: #aab9d4;
}

.stTabs [aria-selected="true"] {
    color: #7db3ff !important;
}

hr {
    border-color: #263653;
}

.footer {
    color: #687c9d;
    font-size: 11px;
    text-align: center;
    padding: 25px 0 5px 0;
}

div[data-testid="stAlert"] {
    border-radius: 12px;
}
</style>
""", unsafe_allow_html=True)

# -----------------------------------------
# MARKET DATA
# -----------------------------------------

@st.cache_data(ttl=300)
def get_market_quote(symbol):
    try:
        data = yf.Ticker(symbol).history(period="5d")

        if data.empty or len(data) < 2:
            return None, None, None

        latest = float(data["Close"].iloc[-1])
        previous = float(data["Close"].iloc[-2])

        if previous == 0:
            return latest, None, None

        change = latest - previous
        percent = (change / previous) * 100

        return latest, change, percent

    except Exception:
        return None, None, None


@st.cache_data(ttl=300)
def get_chart_data(symbol):
    try:
        data = yf.Ticker(symbol).history(period="1mo")

        if data.empty:
            return pd.DataFrame()

        return data[["Close"]].dropna()

    except Exception:
        return pd.DataFrame()


def format_price(value):
    if value is None:
        return "Unavailable"
    return f"₹{value:,.2f}"


def show_market_card(title, symbol):
    price, change, percent = get_market_quote(symbol)

    if price is None:
        value_text = "Unavailable"
        change_text = "Market data unavailable"
        change_class = "neutral"
    else:
        value_text = f"{price:,.2f}"
        change_text = f"{change:+,.2f} ({percent:+.2f}%)"
        change_class = "positive" if change >= 0 else "negative"

    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-name">{title}</div>
        <div class="metric-value">{value_text}</div>
        <div class="metric-change {change_class}">{change_text}</div>
    </div>
    """, unsafe_allow_html=True)


def navigate_to_page(page):
    """Keep the sidebar widget and active page in sync."""
    st.session_state.page_navigation = page
    st.session_state.active_page = page


def go_to_dashboard():
    navigate_to_page("Dashboard")


# -----------------------------------------
# SIDEBAR
# -----------------------------------------

with st.sidebar:
    st.markdown("""
    <div style="padding: 10px 0 25px 0;">
        <div class="brand">SIGNAL<span>DESK</span></div>
        <div class="brand-sub">INTELLIGENCE TERMINAL</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### WORKSPACE")

    pages = (["Competition Desk"] if COMPETITION_MODE else [
        "Dashboard", "Dataset Lab", "AI Research", "Agent Debate",
        "Forecast Centre", "News Verification", "Evidence Centre",
        "Paper Portfolio", "Risk Manager", "Forecast History"
    ])

    selected_page = st.radio(
        "Navigation",
        pages,
        index=pages.index(st.session_state.page_navigation),
        key="page_navigation",
        label_visibility="collapsed"
    )

    st.session_state.active_page = selected_page

    st.divider()

    if not COMPETITION_MODE:
        st.markdown("### YOUR WATCHLIST")

    for stock in st.session_state.watchlist:
        st.markdown(
            f"<div class='stock-chip'>"
            f"<div class='stock-symbol'>◈ {stock}</div>"
            f"<div class='stock-note'>Click research to analyse</div>"
            f"</div>",
            unsafe_allow_html=True
        )

    st.divider()

    if COMPETITION_MODE:
        st.info("Competition mode · external market sources disabled")
    else:
        st.markdown("""
        <div style="background:#14233b;padding:14px;border-radius:13px;border:1px solid #2a4166;">
            <div style="color:#7fb4ff;font-size:11px;font-weight:700;letter-spacing:2px;">
                SYSTEM STATUS
            </div>
            <div style="color:#45d6a1;font-size:14px;margin-top:8px;">
                ● Dashboard online
            </div>
            <div style="color:#91a2bf;font-size:11px;margin-top:5px;">
                Market data availability depends on the data provider.
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.caption("SignalDesk AI • Educational research only")
    if is_ai_configured():
        st.success("AI provider connected", icon="🤖")
    else:
        st.info("AI provider not configured — rule-based tools remain available.", icon="ℹ️")


# -----------------------------------------
# PAGE-SPECIFIC VISUAL THEMES
# -----------------------------------------

page_themes = {
    "Competition Desk": {
        "accent": "#39b8a5", "glow": "rgba(57, 184, 165, .18)",
        "deep": "#102c2d", "secondary": "#174347"
    },
    "Dashboard": {
        "accent": "#63b8ff",
        "glow": "rgba(64, 145, 255, .22)",
        "deep": "#101e36",
        "secondary": "#192d4b"
    },
    "Dataset Lab": {
        "accent": "#5ec7c2",
        "glow": "rgba(45, 190, 180, .18)",
        "deep": "#102b31",
        "secondary": "#16434a"
    },
    "AI Research": {
        "accent": "#42e0c1",
        "glow": "rgba(34, 207, 177, .20)",
        "deep": "#0d2829",
        "secondary": "#123b3b"
    },
    "Agent Debate": {
        "accent": "#ffad66",
        "glow": "rgba(255, 143, 72, .22)",
        "deep": "#302014",
        "secondary": "#422b1b"
    },
    "Forecast Centre": {
        "accent": "#b69aff",
        "glow": "rgba(151, 112, 255, .24)",
        "deep": "#211a3c",
        "secondary": "#30234f"
    },
    "News Verification": {
        "accent": "#ffc66d",
        "glow": "rgba(255, 177, 66, .20)",
        "deep": "#302719",
        "secondary": "#49371e"
    },
    "Evidence Centre": {
        "accent": "#7ce0a0",
        "glow": "rgba(75, 205, 130, .20)",
        "deep": "#142b25",
        "secondary": "#1c4032"
    },
    "Paper Portfolio": {
        "accent": "#62d6e8",
        "glow": "rgba(66, 194, 222, .20)",
        "deep": "#102b36",
        "secondary": "#174252"
    },
    "Risk Manager": {
        "accent": "#ff8297",
        "glow": "rgba(255, 104, 137, .20)",
        "deep": "#321c2a",
        "secondary": "#482437"
    },
    "Forecast History": {
        "accent": "#c0a6ff",
        "glow": "rgba(165, 130, 255, .20)",
        "deep": "#241d39",
        "secondary": "#33284d"
    }
}

active_theme = page_themes.get(
    st.session_state.active_page,
    page_themes["Dashboard"]
)

st.markdown(f"""
<style>
:root {{
    --page-accent: {active_theme["accent"]};
    --page-glow: {active_theme["glow"]};
    --page-deep: {active_theme["deep"]};
    --page-secondary: {active_theme["secondary"]};
}}

.hero {{
    background:
        radial-gradient(circle at 88% 18%, var(--page-glow), transparent 34%),
        linear-gradient(118deg, var(--page-deep), #121a2c 58%, var(--page-secondary));
    border: 1px solid color-mix(in srgb, var(--page-accent) 42%, #263653);
    box-shadow: 0 18px 55px rgba(0, 0, 0, .18);
}}

.hero-kicker,
.mini-label {{
    color: var(--page-accent) !important;
}}

.hero-orb {{
    background: radial-gradient(circle, var(--page-glow), transparent 72%);
    border-color: color-mix(in srgb, var(--page-accent) 35%, transparent);
    box-shadow: 0 0 75px var(--page-glow);
}}

.section-heading {{
    border-left: 3px solid var(--page-accent);
    padding-left: 12px;
}}

.metric-card {{
    border-top: 2px solid color-mix(in srgb, var(--page-accent) 72%, transparent);
    transition: transform .2s ease, border-color .2s ease, box-shadow .2s ease;
}}

.metric-card:hover,
.panel:hover {{
    border-color: color-mix(in srgb, var(--page-accent) 48%, #263653);
    box-shadow: 0 12px 30px rgba(0, 0, 0, .16);
    transform: translateY(-2px);
}}

.stButton > button {{
    background: linear-gradient(105deg, var(--page-accent), var(--page-secondary)) !important;
    color: #08111d !important;
}}

.stTabs [aria-selected="true"] {{
    color: var(--page-accent) !important;
    border-bottom-color: var(--page-accent) !important;
}}

div[data-testid="stSidebar"] [role="radiogroup"] label[data-checked="true"] {{
    background: color-mix(in srgb, var(--page-accent) 15%, transparent);
    border-radius: 10px;
}}

div[data-testid="stSidebar"] [role="radiogroup"] label:hover {{
    background: color-mix(in srgb, var(--page-accent) 9%, transparent);
    border-radius: 10px;
}}

.stProgress > div > div > div > div {{
    background-color: var(--page-accent);
}}

</style>
""", unsafe_allow_html=True)

# -----------------------------------------
# LIGHT INTERFACE OVERRIDES
# -----------------------------------------

st.markdown("""
<style>
:root {
    color-scheme: light;
}
.stApp {
    background:
        radial-gradient(ellipse at 8% 0%, rgba(95, 160, 230, .10), transparent 32%),
        radial-gradient(ellipse at 95% 4%, rgba(180, 150, 230, .10), transparent 30%),
        #f4f7fb !important;
    color: #243247 !important;
}
[data-testid="stAppViewContainer"],
[data-testid="stMain"] {
    background: transparent !important;
}
.block-container {
    color: #243247 !important;
}
section[data-testid="stSidebar"] {
    background: #ffffff !important;
    border-right: 1px solid #e3eaf3 !important;
    box-shadow: 5px 0 24px rgba(32, 55, 85, .04);
}
section[data-testid="stSidebar"] * {
    color: #334155 !important;
}
.brand {
    color: #17263d !important;
}
.brand span {
    color: #397ed5 !important;
}
.brand-sub,
.mini-label {
    color: #718096 !important;
}
.hero {
    background:
        radial-gradient(circle at 88% 18%, var(--page-glow), transparent 36%),
        linear-gradient(120deg, #ffffff, #f7f9fd 62%, #eef3fa) !important;
    border: 1px solid color-mix(in srgb, var(--page-accent) 45%, #dce5f0) !important;
    box-shadow: 0 16px 40px rgba(39, 62, 91, .07) !important;
}
.hero h1 {
    color: #17263d !important;
}
.hero p {
    color: #596b82 !important;
}
.hero-kicker {
    color: var(--page-accent) !important;
}
.section-heading {
    color: #1d2d43 !important;
}
.metric-card,
.panel,
.stock-chip {
    background: #ffffff !important;
    border: 1px solid #e2e9f2 !important;
    box-shadow: 0 8px 22px rgba(36, 58, 86, .045);
}
.metric-name,
.panel-subtitle,
.stock-note {
    color: #718096 !important;
}
.metric-value,
.panel-title,
.stock-symbol {
    color: #1d2d43 !important;
}
.metric-change.neutral,
.neutral {
    color: #718096 !important;
}
.stTextInput input,
.stTextArea textarea,
.stNumberInput input {
    background: #ffffff !important;
    color: #243247 !important;
    border: 1px solid #d5dfeb !important;
    border-radius: 10px !important;
}
div[data-baseweb="select"] > div {
    background: #ffffff !important;
    border-color: #d5dfeb !important;
}
div[data-baseweb="select"] * {
    color: #243247 !important;
}
.stButton > button {
    background: var(--page-accent) !important;
    color: #17263d !important;
    border: 1px solid color-mix(in srgb, var(--page-accent) 70%, #ffffff) !important;
    box-shadow: 0 5px 14px rgba(40, 60, 90, .08);
}
.stButton > button:hover {
    filter: brightness(.96);
    box-shadow: 0 8px 18px rgba(40, 60, 90, .12);
}
.stTabs [data-baseweb="tab"] {
    color: #66778d !important;
}
.stTabs [aria-selected="true"] {
    color: #243247 !important;
}
hr {
    border-color: #e1e8f0 !important;
}
.footer {
    color: #8190a4 !important;
}
div[data-testid="stAlert"] {
    background: #ffffff;
    border: 1px solid #e2e9f2;
    color: #334155;
}
div[data-testid="stSidebar"] [role="radiogroup"] label {
    border-radius: 10px;
}
div[data-testid="stSidebar"] [role="radiogroup"] label:hover {
    background: #f2f6fb !important;
}
div[data-testid="stSidebar"] [role="radiogroup"] label[data-checked="true"] {
    background: #edf3fa !important;
}
[data-testid="stDataFrame"],
[data-testid="stTable"] {
    background: #ffffff !important;
}
</style>
""", unsafe_allow_html=True)


# -----------------------------------------
# FORECAST MODEL: LEAKAGE-AWARE WALK-FORWARD TEST
# -----------------------------------------

def make_forecast_features(close):
    """Create features using prices available on each prediction date only."""
    close = close.astype(float).dropna()
    returns = close.pct_change()
    features = pd.DataFrame(index=close.index)
    features["momentum_5"] = close.pct_change(5)
    features["momentum_20"] = close.pct_change(20)
    features["momentum_60"] = close.pct_change(60)
    features["volatility_20"] = returns.rolling(20).std()
    sma20 = close.rolling(20).mean()
    sma50 = close.rolling(50).mean()
    features["sma_gap"] = (sma20 / sma50) - 1
    return features.replace([np.inf, -np.inf], np.nan)


def fit_direction_model(x_train, y_train, steps=350):
    """Small regularized logistic model implemented with NumPy."""
    means = x_train.mean(axis=0)
    scales = x_train.std(axis=0)
    scales = np.where(scales < 1e-8, 1.0, scales)
    x_scaled = (x_train - means) / scales
    x_design = np.column_stack([np.ones(len(x_scaled)), x_scaled])
    weights = np.zeros(x_design.shape[1], dtype=float)
    for _ in range(steps):
        logits = np.clip(x_design @ weights, -25, 25)
        probabilities = 1.0 / (1.0 + np.exp(-logits))
        gradient = (x_design.T @ (probabilities - y_train)) / len(y_train)
        gradient[1:] += 0.02 * weights[1:]
        weights -= 0.08 * gradient
    return means, scales, weights


def predict_direction_probability(model, x_row):
    means, scales, weights = model
    scaled = (x_row - means) / scales
    design = np.concatenate([[1.0], scaled])
    logit = float(np.clip(design @ weights, -25, 25))
    return float(1.0 / (1.0 + np.exp(-logit)))


def run_walk_forward_forecast(close, horizon_days):
    """
    Predict positive/negative forward returns in chronological order.
    Each test prediction only trains on labels whose full outcome was
    already observable before that prediction date.
    """
    close = close.astype(float).dropna()
    features = make_forecast_features(close)
    forward_returns = close.shift(-horizon_days) / close - 1.0
    labels = (forward_returns > 0).astype(float)

    data = features.copy()
    data["label"] = labels
    data = data.dropna(subset=list(features.columns))
    feature_names = list(features.columns)

    if len(data) < 180:
        raise ValueError("At least 180 usable historical observations are required.")

    x_all = data[feature_names].to_numpy(dtype=float)
    y_all = data["label"].to_numpy(dtype=float)
    original_positions = close.index.get_indexer(data.index)

    test_start = max(130, len(close) - 140)
    test_probabilities = []
    test_baseline_probabilities = []
    test_outcomes = []

    for position in range(test_start, len(close) - horizon_days):
        # Only train on examples whose forward outcome ended before this date.
        train_mask = original_positions + horizon_days < position
        train_indices = np.where(train_mask)[0]
        if len(train_indices) > 400:
            train_indices = train_indices[-400:]
        if len(train_indices) < 80:
            continue

        model = fit_direction_model(
            x_all[train_indices],
            y_all[train_indices]
        )
        current_row_index = np.where(original_positions == position)[0]
        if len(current_row_index) == 0:
            continue
        row = int(current_row_index[0])
        probability = predict_direction_probability(model, x_all[row])
        actual_return = float(forward_returns.loc[data.index[row]])
        if not np.isfinite(actual_return):
            continue
        test_probabilities.append(probability)
        # A fair benchmark uses only the training sample available at that date.
        test_baseline_probabilities.append(float(np.mean(y_all[train_indices])))
        test_outcomes.append(1.0 if actual_return > 0 else 0.0)

    if len(test_probabilities) < 20:
        raise ValueError("Not enough out-of-sample predictions for a meaningful score.")

    probabilities = np.asarray(test_probabilities, dtype=float)
    outcomes = np.asarray(test_outcomes, dtype=float)
    baseline_probabilities = np.asarray(test_baseline_probabilities, dtype=float)
    brier_score = float(np.mean((probabilities - outcomes) ** 2))
    accuracy = float(np.mean((probabilities >= 0.5) == (outcomes == 1)))
    base_rate = float(np.mean(outcomes))
    baseline_brier = float(np.mean((baseline_probabilities - outcomes) ** 2))

    # Train the current model only on fully matured historical labels.
    matured_mask = original_positions + horizon_days < len(close)
    matured_indices = np.where(matured_mask)[0]
    if len(matured_indices) > 400:
        matured_indices = matured_indices[-400:]
    if len(matured_indices) < 80:
        raise ValueError("Not enough matured historical examples for today's forecast.")

    final_model = fit_direction_model(
        x_all[matured_indices],
        y_all[matured_indices]
    )
    latest_features = make_forecast_features(close).iloc[-1].to_numpy(dtype=float)
    latest_probability = predict_direction_probability(final_model, latest_features)

    return {
        "probability_up": latest_probability,
        "brier_score": brier_score,
        "baseline_brier": baseline_brier,
        "accuracy": accuracy,
        "test_count": len(outcomes),
        "base_rate": base_rate,
        "probabilities": probabilities,
        "outcomes": outcomes
    }


# -----------------------------------------
# PAGE ROUTING
# -----------------------------------------

if st.session_state.active_page == "Competition Desk":

    st.markdown("## SignalDesk AI — Competition Research Desk")
    st.caption("Point-in-time research using only the anonymised dataset supplied by the organisers.")
    st.warning(
        "Competition mode is active. External market-data and public-news pages are disabled. "
        "Do not upload files that contain real company identities or shifted-date mappings."
    )
    st.info(
        "Upload the organiser's anonymised price CSV. The app will not guess identities, "
        "fetch external prices, or treat a headline as verified evidence."
    )

    price_file = st.file_uploader(
        "Official anonymised price dataset (CSV)",
        type=["csv"], key="competition_price_upload",
        help="Use only the file supplied by PromptWaves. Maximum accepted size: 20 MB."
    )
    if price_file is None:
        st.session_state.pop("competition_prices", None)
        st.session_state.pop("competition_profile", None)
        st.session_state.pop("competition_forecast", None)
        st.session_state.pop("competition_forecast_error", None)
        st.session_state.pop("competition_price_fingerprint", None)
    if price_file is not None:
        fingerprint = hashlib.sha256(price_file.getvalue()).hexdigest()
        if st.session_state.get("competition_price_fingerprint") != fingerprint:
            st.session_state.pop("competition_prices", None)
            st.session_state.pop("competition_profile", None)
            st.session_state.pop("competition_forecast", None)
            st.session_state.pop("competition_forecast_error", None)
            st.session_state.pop("competition_debate", None)
            st.session_state["competition_paper_positions"] = {}
            st.session_state["competition_paper_cash"] = 1000000.0
            st.session_state["competition_price_fingerprint"] = fingerprint
        if price_file.size > 20 * 1024 * 1024:
            st.error("File exceeds the 20 MB safety limit. Use the official smaller export.")
        else:
            try:
                price_frame = pd.read_csv(price_file, low_memory=False)
                if price_frame.empty or price_frame.shape[1] < 3:
                    raise CompetitionDataError("The CSV must contain at least three columns and one data row.")
                suggested = infer_price_columns(price_frame.columns)
                columns = list(price_frame.columns)
                with st.form("competition_price_mapping"):
                    st.subheader("Confirm the anonymised price schema")
                    date_col = st.selectbox("Date column", columns, index=columns.index(suggested["date"]) if suggested["date"] in columns else 0)
                    company_col = st.selectbox("Anonymised company-code column", columns, index=columns.index(suggested["company"]) if suggested["company"] in columns else min(1, len(columns)-1))
                    close_col = st.selectbox("Closing-price column", columns, index=columns.index(suggested["close"]) if suggested["close"] in columns else min(2, len(columns)-1))
                    load_prices = st.form_submit_button("Validate organiser dataset", use_container_width=True)
                if load_prices:
                    clean_prices, profile = prepare_anonymised_prices(price_frame, date_col, company_col, close_col)
                    st.session_state["competition_prices"] = clean_prices
                    st.session_state["competition_profile"] = profile
                    st.session_state.pop("competition_forecast", None)
                    st.success("Dataset passed structural validation. No external market source was used.")
            except (UnicodeDecodeError, pd.errors.ParserError, CompetitionDataError, ValueError) as error:
                st.error(f"Dataset validation failed: {error}")
            except Exception:
                st.error("The uploaded CSV could not be processed. Check the file encoding and column structure.")

    prices = st.session_state.get("competition_prices")
    if prices is not None:
        profile = st.session_state["competition_profile"]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Anonymised companies", profile["company_count"])
        m2.metric("Market dates", profile["date_count"])
        m3.metric("Valid price rows", f'{profile["valid_rows"]:,}')
        m4.metric("Rows removed", f'{profile["input_rows"] - profile["valid_rows"]:,}')
        st.caption(
            f'Dataset window: {profile["first_date"]} to {profile["last_date"]}. '
            f'Benchmark: {profile["benchmark_method"]}.'
        )
        st.dataframe(prices.head(12), use_container_width=True, hide_index=True)

        if st.button("Run 4-week relative-performance forecast", type="primary", use_container_width=True):
            try:
                st.session_state.pop("competition_forecast", None)
                with st.spinner("Running chronological, outcome-maturity-aware evaluation..."):
                    forecast_record = evaluate_and_forecast(prices)
                    forecast_record["generated_at_utc"] = datetime.now(timezone.utc).isoformat()
                    forecast_record["dataset_sha256"] = st.session_state.get("competition_price_fingerprint")
                    forecast_record["model_version"] = "signaldesk-relative-performance-v1"
                    st.session_state["competition_forecast"] = forecast_record
                st.session_state["competition_forecast_error"] = None
            except CompetitionDataError as error:
                st.session_state["competition_forecast_error"] = str(error)
        if st.session_state.get("competition_forecast_error"):
            st.error(st.session_state["competition_forecast_error"])

        result = st.session_state.get("competition_forecast")
        if result:
            st.subheader("Forecast calibration and out-of-sample results")
            a, b, c, d = st.columns(4)
            a.metric("Brier score", f'{result["brier_score"]:.4f}', help="Lower is better; 0 is perfect.")
            b.metric("Baseline Brier", f'{result["baseline_brier"]:.4f}')
            c.metric("Brier skill", "N/A" if result["brier_skill_score"] is None else f'{result["brier_skill_score"]:.2%}')
            d.metric("Out-of-sample cases", f'{result["test_count"]:,}')
            if result["brier_score"] < result["baseline_brier"]:
                st.success("The model beat the historical base-rate benchmark on this evaluation window.")
            else:
                st.warning("The model did not beat the base-rate benchmark. Do not present it as a validated edge.")
            st.write(f'**Forecast date:** {result["forecast_date"]} · **Horizon:** 20 trading sessions')
            st.write("**Target:** probability of outperforming the equal-weighted anonymised-company market proxy.")
            st.caption(result["interpretation"])
            st.info(
                "How to read this: lower Brier is better. Brier skill above zero means "
                "the model beat the historical base-rate forecast on this test window. "
                "The reliability table compares predicted probabilities with observed frequencies; "
                "a small sample or uneven bins can make calibration uncertain."
            )
            st.caption(
                f'Forecast generated: {result.get("generated_at_utc", "timestamp unavailable")} · '
                f'Model: {result.get("model_version", "unknown")} · '
                f'Dataset SHA-256: {str(result.get("dataset_sha256", ""))[:16]}…'
            )
            st.subheader("Company-level forecast probabilities")
            st.dataframe(result["predictions"], use_container_width=True, hide_index=True)
            st.subheader("Reliability / calibration table")
            if result["calibration_bins"]:
                st.dataframe(pd.DataFrame(result["calibration_bins"]), use_container_width=True, hide_index=True)
            else:
                st.info("Not enough forecasts per probability band to assess calibration.")
            st.download_button(
                "Download forecast outputs",
                data=result["predictions"].to_csv(index=False).encode("utf-8"),
                file_name="signaldesk_competition_forecasts.csv",
                mime="text/csv",
            )
            forecast_json = {
                key: value for key, value in result.items() if key != "predictions"
            }
            forecast_json["predictions"] = result["predictions"].to_dict(orient="records")
            st.download_button(
                "Download timestamped forecast commitment (JSON)",
                data=json.dumps(forecast_json, indent=2, default=str).encode("utf-8"),
                file_name="signaldesk_forecast_commitment.json",
                mime="application/json",
            )
            st.caption("Important: the current implementation uses an equal-weighted anonymised-market proxy, not an organiser-provided index. Confirm the benchmark definition before final scoring.")

    st.divider()
    st.subheader("Evidence and citation integrity")
    st.caption("Upload the organiser's source-document export with document_id, title, content and optional company_code/source fields.")
    document_file = st.file_uploader("Source documents CSV (optional)", type=["csv"], key="competition_documents")
    if document_file is None:
        st.session_state.pop("competition_documents", None)
        st.session_state.pop("competition_citation_result", None)
        st.session_state.pop("competition_documents_fingerprint", None)
    if document_file is not None:
        document_fingerprint = hashlib.sha256(document_file.getvalue()).hexdigest()
        if st.session_state.get("competition_documents_fingerprint") != document_fingerprint:
            st.session_state.pop("competition_documents", None)
            st.session_state.pop("competition_citation_result", None)
            st.session_state["competition_documents_fingerprint"] = document_fingerprint
        if document_file.size > 20 * 1024 * 1024:
            st.error("Document file exceeds the 20 MB safety limit.")
        else:
            try:
                docs_frame = pd.read_csv(document_file, low_memory=False)
                required_docs = {"document_id", "title", "content"}
                if not required_docs.issubset(docs_frame.columns):
                    st.error("Document CSV must contain document_id, title and content columns. Map/rename columns in a copy first.")
                else:
                    st.session_state["competition_documents"] = docs_frame.fillna("").to_dict("records")
                    st.success(f'Loaded {len(docs_frame):,} source documents for local citation checks.')
            except Exception:
                st.error("Could not read the document CSV.")
    documents = st.session_state.get("competition_documents", [])
    if documents:
        with st.form("competition_claim_form"):
            claim_text = st.text_area("Research claim to audit", help="Write one factual claim. The checker verifies source identity and exact passage presence, not whether the passage logically proves the claim.")
            doc_ids = [str(doc.get("document_id", "")) for doc in documents]
            chosen_doc = st.selectbox("Source document", doc_ids)
            selected_doc = next((doc for doc in documents if str(doc.get("document_id", "")) == chosen_doc), {})
            excerpt = st.text_area("Exact source passage")
            save_claim = st.form_submit_button("Check citation integrity")
        if save_claim:
            citation_results = verify_citations(
                [{"claim_id": "manual-claim", "claim": claim_text,
                  "citations": [{"document_id": chosen_doc, "passage": excerpt}]}],
                documents,
            )
            st.session_state["competition_citation_result"] = citation_results
        if st.session_state.get("competition_citation_result"):
            citation_result = st.session_state["competition_citation_result"][0]
            st.metric("Citation status", citation_result["citation_status"])
            st.caption(citation_result.get("note", "Exact source-passage check only."))
    else:
        st.info("Citation checking is unavailable until the official source-document export is uploaded. Do not invent citations.")

    st.divider()
    st.subheader("Manipulation resistance and live Market Shock feed")
    feed_file = st.file_uploader("Organiser news/social feed CSV (optional)", type=["csv"], key="competition_feed")
    if feed_file is not None:
        if feed_file.size > 20 * 1024 * 1024:
            st.error("Feed file exceeds the 20 MB safety limit.")
        else:
            try:
                feed_frame = pd.read_csv(feed_file, low_memory=False).fillna("")
                if not {"title", "source"}.issubset(feed_frame.columns):
                    st.error("Feed CSV must contain title and source columns.")
                else:
                    feed_fingerprint = hashlib.sha256(feed_file.getvalue()).hexdigest()
                    if st.session_state.get("competition_feed_fingerprint") != feed_fingerprint:
                        st.session_state.pop("competition_feed_items", None)
                        st.session_state["competition_feed_items"] = feed_frame.to_dict("records")
                        st.session_state["competition_feed_fingerprint"] = feed_fingerprint
            except Exception:
                st.error("Could not read the feed CSV.")
    if "competition_feed_items" not in st.session_state:
        st.session_state["competition_feed_items"] = []
    with st.form("live_market_shock_feed_form"):
        live_title = st.text_input("Add a live feed item / Market Shock")
        live_source = st.text_input("Source label", value="Judge-added live item")
        live_content = st.text_area("Feed content / claim")
        add_live_item = st.form_submit_button("Add item and re-run screening")
    if add_live_item:
        if live_title.strip():
            st.session_state["competition_feed_items"].append({
                "title": live_title.strip(), "source": live_source.strip(),
                "content": live_content.strip(), "timestamp": datetime.now(timezone.utc).isoformat(),
            })
            st.success("Live item added to this session's feed.")
        else:
            st.warning("Enter a title before adding a feed item.")
    feed_results = screen_feed_items(st.session_state["competition_feed_items"])
    if feed_results:
        st.dataframe(pd.DataFrame([{
            "Title": item.get("title", ""),
            "Source": item.get("source", ""),
            "Duplicate": item.get("near_duplicate", False),
            "Prompt injection": item.get("prompt_injection", {}).get("flagged", False),
            "Review required": item.get("review_required", False),
        } for item in feed_results]), use_container_width=True, hide_index=True)
        injection_count = sum(item.get("prompt_injection", {}).get("flagged", False) for item in feed_results)
        duplicate_count = sum(item.get("near_duplicate", False) for item in feed_results)
        st.metric("Injection-like items", injection_count)
        st.metric("Duplicate items", duplicate_count)
        st.caption("Flags are triage signals. They do not establish that a source or claim is false or coordinated.")

    if prices is not None:
        st.divider()
        st.subheader("Multi-agent research debate")
        company_codes = sorted(prices["company_code"].astype(str).unique().tolist())
        chosen_company = st.selectbox("Select anonymised company code", company_codes)
        if st.button("Run Bull / Bear / Neutral / Judge debate", use_container_width=True):
            safe_documents = []
            for document in documents:
                document_company = str(document.get("company_code", "")).strip()
                if document_company and document_company != chosen_company:
                    continue
                body = str(document.get("content", ""))
                if not detect_prompt_injection(body)["flagged"]:
                    safe_documents.append({
                        "document_id": str(document.get("document_id", "")),
                        "claim": str(document.get("title", "Dataset document")),
                        "source_title": str(document.get("title", "Dataset document")),
                        "source_url": str(document.get("source_url", document.get("source", ""))),
                        "passage": body[:1200],
                        "status": "Not independently authenticated",
                    })
                if len(safe_documents) >= 8:
                    break
            safe_headlines = [{
                "title": item.get("title", ""),
                "source": item.get("source", ""),
                "published": item.get("timestamp", ""),
                "link": item.get("link", ""),
                "flags": item.get("flags", []),
                "content": item.get("content", ""),
            } for item in feed_results if not item.get("prompt_injection", {}).get("flagged", False)]
            probability = None
            if result is not None:
                match = result["predictions"][result["predictions"]["company_code"] == chosen_company]
                if not match.empty:
                    probability = float(match.iloc[0]["probability_to_beat_market_proxy"])
            debate_context = {
                "symbol": chosen_company,
                "metrics": {},
                "headlines": safe_headlines[:8],
                "evidence": safe_documents[:8],
                "forecast": {
                    "direction": "outperform" if probability is not None and probability >= 0.5 else "underperform or unavailable",
                    "probability_up": probability,
                    "horizon": "20 trading sessions",
                },
            }
            try:
                if is_ai_configured():
                    with st.spinner("Three independent AI analysts and a Judge are reviewing the supplied dataset context..."):
                        st.session_state["competition_debate"] = run_multi_agent_debate(debate_context)
                    st.session_state["competition_debate_mode"] = "LLM-assisted"
                else:
                    st.session_state["competition_debate"] = rule_based_debate(prices, chosen_company)
                    st.session_state["competition_debate_mode"] = "Deterministic offline fallback"
            except (AIProviderError, CompetitionDataError) as error:
                st.error(f"Debate could not run: {error}")
        if st.session_state.get("competition_debate"):
            st.caption("Debate mode: " + st.session_state.get("competition_debate_mode", "Unknown"))
            debate = st.session_state["competition_debate"]
            for role in ("bull", "bear", "neutral", "judge"):
                with st.expander(role.title() + " agent", expanded=(role == "judge")):
                    st.write(debate.get(role, "No output returned."))
                    if st.session_state.get("competition_debate_mode") == "LLM-assisted":
                        citation_audit = audit_agent_citations(debate.get(role, ""), documents)
                        st.caption(
                            f'Citation audit: {citation_audit["status"]} · '
                            f'{citation_audit["verified_count"]}/{citation_audit["citation_count"]} exact quotes found'
                        )
                        st.caption(citation_audit["note"])

    st.divider()
    st.subheader("Paper portfolio risk gate")
    st.caption("The risk gate is a simulation only. Limits are conservative defaults, not organiser-prescribed thresholds.")
    if "competition_paper_cash" not in st.session_state:
        st.session_state["competition_paper_cash"] = 1000000.0
    if "competition_paper_positions" not in st.session_state:
        st.session_state["competition_paper_positions"] = {}
    paper_cash = float(st.session_state["competition_paper_cash"])
    paper_positions = st.session_state["competition_paper_positions"]
    paper_holdings_value = sum(float(item["value"]) for item in paper_positions.values())
    portfolio_value = paper_cash + paper_holdings_value
    current_drawdown = 0.0
    if prices is not None and paper_positions:
        risk_pivot = prices.pivot_table(index="date", columns="company_code", values="close", aggfunc="last").sort_index()
        risk_codes = [code for code in paper_positions if code in risk_pivot.columns]
        if risk_codes:
            risk_weights = {
                code: float(paper_positions[code]["value"]) / max(1.0, portfolio_value)
                for code in risk_codes
            }
            risk_returns = risk_pivot[risk_codes].pct_change().fillna(0.0)
            risk_portfolio_returns = risk_returns.mul(pd.Series(risk_weights), axis=1).sum(axis=1)
            risk_metrics = portfolio_performance(risk_portfolio_returns)
            current_drawdown = float(risk_metrics.get("current_drawdown") or 0.0)
    st.metric("Virtual portfolio value", f"₹{portfolio_value:,.2f}")
    st.caption(f"Current drawdown estimate from uploaded anonymised history: {current_drawdown:.2%}")
    if prices is not None:
        paper_codes = sorted(prices["company_code"].astype(str).unique().tolist())
        with st.form("competition_paper_trade_form"):
            trade_company = st.selectbox("Anonymised company", paper_codes)
            trade_sector = st.text_input("Sector label from organiser data", value="Unclassified")
            proposed_value = st.number_input("Allocation to add (virtual)", min_value=1.0, value=25000.0, step=5000.0)
            record_paper_trade = st.form_submit_button("Validate limits and record paper allocation")
        if record_paper_trade:
            existing_position = float(paper_positions.get(trade_company, {}).get("value", 0.0))
            normalized_sector = trade_sector.strip() or "Unclassified"
            existing_sector = sum(
                float(item["value"]) for item in paper_positions.values()
                if str(item.get("sector", "")).strip().lower() == normalized_sector.lower()
            )
            decision = assess_trade(
                portfolio_value=portfolio_value, proposed_value=proposed_value,
                existing_position_value=existing_position, existing_sector_value=existing_sector,
                drawdown=current_drawdown,
            )
            if proposed_value > paper_cash:
                st.error("Trade blocked: insufficient virtual cash.")
            elif not decision["approved"]:
                st.error("Trade blocked: " + " ".join(decision["reasons"]))
            else:
                old = paper_positions.get(trade_company, {"value": 0.0, "sector": normalized_sector})
                paper_positions[trade_company] = {
                    "value": float(old["value"]) + float(proposed_value),
                    "sector": str(old.get("sector", normalized_sector)) or normalized_sector,
                }
                st.session_state["competition_paper_cash"] = paper_cash - float(proposed_value)
                st.session_state["competition_paper_positions"] = paper_positions
                st.success("Virtual allocation recorded. No real order was placed.")
                st.rerun()
    if paper_positions:
        st.dataframe(pd.DataFrame([
            {"Company code": code, "Sector": item["sector"], "Virtual allocation": item["value"]}
            for code, item in paper_positions.items()
        ]), use_container_width=True, hide_index=True)
        if prices is not None:
            pivot = prices.pivot_table(index="date", columns="company_code", values="close", aggfunc="last").sort_index()
            held_codes = [code for code in paper_positions if code in pivot.columns]
            if held_codes:
                weights = {
                    code: float(paper_positions[code]["value"]) / max(1.0, portfolio_value)
                    for code in held_codes
                }
                historical_returns = pivot[held_codes].pct_change().fillna(0.0)
                portfolio_returns = historical_returns.mul(pd.Series(weights), axis=1).sum(axis=1)
                performance = portfolio_performance(portfolio_returns)
                st.subheader("Historical portfolio diagnostics")
                r1, r2 = st.columns(2)
                r1.metric("Annualised Sharpe", "N/A" if performance.get("annualized_sharpe") is None else f'{performance["annualized_sharpe"]:.2f}')
                r2.metric("Historical max drawdown", "N/A" if performance.get("max_drawdown") is None else f'{performance["max_drawdown"]:.2%}')
                shock_pct = st.slider("Stress scenario market shock (%)", min_value=-50.0, max_value=10.0, value=-10.0, step=1.0)
                stress = stress_test(weights, {code: shock_pct / 100.0 for code in weights})
                st.metric("Estimated stress-scenario portfolio return", f'{stress["estimated_return"]:.2%}')
                st.caption("Static current-weight reconstruction over uploaded history; not a live or walk-forward result. Stress scenarios are deterministic, not probabilities.")
        if st.button("Reset paper portfolio", type="secondary"):
            st.session_state["competition_paper_cash"] = 1000000.0
            st.session_state["competition_paper_positions"] = {}
            st.rerun()
    st.caption("Default guardrails: 10% single-position cap, 25% sector cap and a 15% drawdown stop. These are conservative prototype settings, not thresholds specified by the organisers.")
    st.caption("Competition mode is session-scoped. Uploads and judge-added feed items are not permanently stored. All forecasts are experimental; no investment advice or real trades.")
    
elif st.session_state.active_page == "Dataset Lab":

    st.markdown("""
    <div class="hero">
        <div class="hero-kicker">SIGNALDESK AI / DATA QUALITY WORKSPACE</div>
        <h1>Dataset Lab.</h1>
        <p>Inspect competition or research CSV files, understand their schema,
        identify data-quality issues and prepare a clean price series without
        silently changing the app's live forecasting data.</p>
    </div>
    """, unsafe_allow_html=True)

    st.info(
        "Upload the official competition dataset here when you find it. "
        "This workspace profiles the file locally in your session; it does not "
        "send the dataset to the AI provider or automatically replace Yahoo Finance data."
    )
    uploaded_dataset = st.file_uploader(
        "Upload a CSV dataset",
        type=["csv"],
        help="CSV only for this first version. Do not upload passwords, API keys or personal data."
    )

    if uploaded_dataset is not None:
        try:
            uploaded_frame = pd.read_csv(uploaded_dataset)
        except Exception as error:
            st.error("The CSV could not be read. Check its encoding and file format.")
            uploaded_frame = None

        if uploaded_frame is not None and len(uploaded_frame.columns) == 0:
            st.error("This CSV has no column headers. Add a header row and upload it again.")
            uploaded_frame = None

        if uploaded_frame is not None:
            import hashlib
            upload_fingerprint = hashlib.sha256(uploaded_dataset.getvalue()).hexdigest()
            if st.session_state.get("dataset_lab_upload_fingerprint") != upload_fingerprint:
                st.session_state.pop("dataset_lab_normalized", None)
                st.session_state.pop("dataset_lab_quality", None)
                st.session_state.pop("dataset_lab_filename", None)
                st.session_state["dataset_lab_upload_fingerprint"] = upload_fingerprint

            profile = profile_dataset(uploaded_frame)
            st.markdown('<div class="section-heading">📊 Dataset overview</div>', unsafe_allow_html=True)
            p1, p2, p3, p4 = st.columns(4)
            p1.metric("Rows", f"{profile['rows']:,}")
            p2.metric("Columns", profile["columns"])
            p3.metric("Duplicate rows", profile["duplicate_rows"])
            p4.metric("Missing cells", f"{profile['missing_cells']:,}")

            st.write("**Detected date range:**", (
                f"{profile['date_range']['start']} to {profile['date_range']['end']}"
                if profile["date_range"] else "No date column detected"
            ))
            st.write("**Detected symbols:**", (
                profile["symbol_count"] if profile["symbol_count"] is not None
                else "No ticker/symbol column detected"
            ))
            st.write("**Suggested columns:**")
            st.json(profile["inferred"])
            st.write("**Missing values by column:**")
            if profile["missing_by_column"]:
                st.dataframe(
                    pd.DataFrame(
                        [{"Column": name, "Missing values": count}
                         for name, count in profile["missing_by_column"].items()]
                    ),
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.success("No missing cells detected in the uploaded file.")

            st.markdown('<div class="section-heading">🔧 Prepare a clean price series</div>', unsafe_allow_html=True)
            inferred = profile["inferred"]
            columns = list(uploaded_frame.columns)
            date_default = columns.index(inferred["date"]) if inferred["date"] in columns else 0
            close_default = columns.index(inferred["close"]) if inferred["close"] in columns else 0
            with st.form("dataset_prepare_form"):
                date_column = st.selectbox("Date column", columns, index=date_default)
                close_column = st.selectbox("Closing-price column", columns, index=close_default)
                symbol_options = ["(No symbol column)"] + columns
                symbol_default = (
                    symbol_options.index(inferred["symbol"])
                    if inferred["symbol"] in columns else 0
                )
                symbol_choice = st.selectbox(
                    "Symbol column (optional)", symbol_options, index=symbol_default
                )
                selected_symbol = st.text_input(
                    "Filter to one symbol (optional)",
                    placeholder="Example: RELIANCE.NS"
                )
                prepare_dataset = st.form_submit_button(
                    "Validate and prepare dataset", use_container_width=True
                )

            if prepare_dataset:
                try:
                    normalized, quality = prepare_market_dataset(
                        uploaded_frame,
                        date_column,
                        close_column,
                        None if symbol_choice == "(No symbol column)" else symbol_choice,
                        selected_symbol.strip() or None,
                    )
                    st.session_state["dataset_lab_normalized"] = normalized
                    st.session_state["dataset_lab_quality"] = quality
                    st.session_state["dataset_lab_filename"] = uploaded_dataset.name
                except Exception as error:
                    st.error("Dataset validation failed: " + str(error))

            normalized = st.session_state.get("dataset_lab_normalized")
            if normalized is not None:
                st.markdown('<div class="section-heading">✅ Validation results</div>', unsafe_allow_html=True)
                quality = st.session_state["dataset_lab_quality"]
                q1, q2, q3, q4 = st.columns(4)
                q1.metric("Valid rows", quality["valid_rows"])
                q2.metric("Invalid dates", quality["invalid_dates"])
                q3.metric("Invalid prices", quality["invalid_or_nonpositive_prices"])
                q4.metric("Duplicates removed", quality["duplicates_removed"])
                if normalized.empty:
                    st.warning("No valid rows remain. Check the selected columns and symbol filter.")
                else:
                    st.dataframe(normalized.head(20), use_container_width=True, hide_index=True)
                    st.download_button(
                        "⬇️ Download normalized CSV",
                        data=normalized.to_csv(index=False).encode("utf-8"),
                        file_name="signaldesk_normalized_dataset.csv",
                        mime="text/csv",
                        use_container_width=True,
                    )
                    st.success(
                        "The cleaned file is ready for review. It has not been used to train "
                        "or score the forecast model; that requires confirmation of the official "
                        "dataset schema, target definition and competition evaluation rules."
                    )
            st.markdown('<div class="section-heading">🔍 Preview uploaded rows</div>', unsafe_allow_html=True)
            st.dataframe(uploaded_frame.head(12), use_container_width=True, hide_index=True)
            st.caption(
                f"File: {uploaded_dataset.name}. Uploaded content remains in this Streamlit "
                "session and is not automatically persisted to the app database."
            )
    else:
        st.info("No dataset uploaded yet. You can still use SignalDesk's existing market-data workspaces.")

    st.button("← Back to Dashboard", key="back_to_dashboard_dataset", on_click=go_to_dashboard)

elif st.session_state.active_page == "AI Research":

    st.markdown("""
    <div class="hero">
        <div class="hero-kicker">SIGNALDESK AI / INTELLIGENCE LAB</div>
        <h1>AI Research Room.</h1>
        <p>Go beyond price movements. Explore company performance,
        technical signals, market developments and research evidence.</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="section-heading">⌕ Select a company to investigate</div>',
                unsafe_allow_html=True)

    with st.form("research_room_form"):
        c1, c2 = st.columns([4, 1])

        with c1:
            research_symbol = st.text_input(
                "Stock symbol",
                value=st.session_state.selected_stock or "RELIANCE.NS",
                placeholder="Example: RELIANCE.NS"
            )

        with c2:
            st.markdown("<div style='height:27px'></div>",
                        unsafe_allow_html=True)
            run_research = st.form_submit_button(
                "Run Analysis ✦",
                use_container_width=True
            )

    if run_research:
        if is_valid_ticker(research_symbol):
            st.session_state.selected_stock = research_symbol.strip().upper()
            st.rerun()
        else:
            st.warning("Enter a valid stock symbol.")

    symbol = st.session_state.selected_stock or "RELIANCE.NS"

    st.markdown(f"""
    <div class="panel">
        <div class="mini-label">CURRENT RESEARCH TARGET</div>
        <div style="font-family:'Space Grotesk';font-size:27px;
                    font-weight:700;color:white;margin-top:8px;">
            {symbol}
        </div>
        <div class="panel-subtitle">Market research and technical overview</div>
    </div>
    """, unsafe_allow_html=True)

    with st.spinner("Collecting market information..."):
        research_data = get_chart_data(symbol)
        current_price, daily_change, daily_percent = get_market_quote(symbol)

    if research_data.empty:
        st.error("No market data found for this symbol. Check the symbol and try again.")
    else:
        close = research_data["Close"].dropna()

        latest = float(close.iloc[-1])
        previous = float(close.iloc[-2]) if len(close) > 1 else latest

        change = latest - previous
        change_percent = (change / previous * 100) if previous else 0

        sma20 = float(close.tail(20).mean())
        sma50 = float(close.tail(50).mean()) if len(close) >= 50 else None

        momentum = (
            (latest / float(close.iloc[-21]) - 1) * 100
            if len(close) > 21 else None
        )

        returns = close.pct_change().dropna()
        volatility = (
            float(returns.tail(30).std() * (252 ** 0.5) * 100)
            if len(returns) >= 2 else None
        )

        # SIMPLE TECHNICAL SIGNAL
        if latest > sma20 and (sma50 is None or latest > sma50):
            technical_view = "Positive technical trend"
            technical_color = "#39d6a0"
        elif latest < sma20 and (sma50 is None or latest < sma50):
            technical_view = "Negative technical trend"
            technical_color = "#ff7185"
        else:
            technical_view = "Mixed technical trend"
            technical_color = "#f3c66b"

        st.markdown('<div class="section-heading">◈ Company market snapshot</div>',
                    unsafe_allow_html=True)

        a, b, c, d = st.columns(4)

        with a:
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-name">LATEST PRICE</div>
                <div class="metric-value">₹{latest:,.2f}</div>
                <div class="metric-change neutral">Latest available close</div>
            </div>
            """, unsafe_allow_html=True)

        with b:
            color = "positive" if change >= 0 else "negative"
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-name">DAILY CHANGE</div>
                <div class="metric-value">{change_percent:+.2f}%</div>
                <div class="metric-change {color}">{change:+.2f} price change</div>
            </div>
            """, unsafe_allow_html=True)

        with c:
            momentum_text = f"{momentum:+.2f}%" if momentum is not None else "N/A"
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-name">21-DAY MOMENTUM</div>
                <div class="metric-value">{momentum_text}</div>
                <div class="metric-change neutral">Historical price movement</div>
            </div>
            """, unsafe_allow_html=True)

        with d:
            volatility_text = f"{volatility:.2f}%" if volatility is not None else "N/A"
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-name">ANNUALISED VOLATILITY</div>
                <div class="metric-value">{volatility_text}</div>
                <div class="metric-change neutral">Based on recent daily returns</div>
            </div>
            """, unsafe_allow_html=True)

        # PRICE CHART
        st.markdown('<div class="section-heading">📈 Price performance</div>',
                    unsafe_allow_html=True)

        period = st.selectbox(
            "Chart period",
            ["1 Month", "3 Months", "6 Months", "1 Year"]
        )

        period_map = {
            "1 Month": "1mo",
            "3 Months": "3mo",
            "6 Months": "6mo",
            "1 Year": "1y"
        }

        chart = yf.Ticker(symbol).history(period=period_map[period])

        if not chart.empty:
            st.line_chart(chart[["Close"]], use_container_width=True)
        else:
            st.warning("Chart data is temporarily unavailable.")

        # TECHNICAL ANALYSIS
        st.markdown('<div class="section-heading">🧠 Technical intelligence</div>',
                    unsafe_allow_html=True)

        left, right = st.columns(2)

        with left:
            st.markdown(f"""
            <div class="panel">
                <div class="panel-title">Technical trend assessment</div>
                <div style="font-size:20px;font-weight:700;
                            color:{technical_color};margin:15px 0;">
                    ● {technical_view}
                </div>
                <div class="panel-subtitle">
                    This assessment compares the latest price with
                    moving averages. It is not a guaranteed prediction.
                </div>
            </div>
            """, unsafe_allow_html=True)

        with right:
            st.markdown("""
            <div class="panel">
                <div class="panel-title">Moving average analysis</div>
            """, unsafe_allow_html=True)

            st.metric("20-day moving average", f"₹{sma20:,.2f}")

            if sma50 is not None:
                st.metric("50-day moving average", f"₹{sma50:,.2f}")
            else:
                st.info("Not enough historical data for a 50-day average.")

            st.markdown("</div>", unsafe_allow_html=True)

        # NEWS RESEARCH
        st.markdown('<div class="section-heading">📰 Company news intelligence</div>',
                    unsafe_allow_html=True)

        news_url = (
            "https://news.google.com/rss/search?q="
            + quote(symbol + " stock company", safe="")
            + "&hl=en-IN&gl=IN&ceid=IN:en"
        )

        with st.spinner("Searching recent news..."):
            try:
                news_feed = feedparser.parse(news_url)
                news_entries = news_feed.entries[:8]
            except Exception:
                news_entries = []

        research_articles = []
        if news_entries:
            for article in news_entries:
                headline = article.get("title", "Untitled article")
                article_link = article.get("link", "")
                published = article.get("published", "Date unavailable")
                source = article.get("source", {}).get("title", "News source")
                research_articles.append({
                    "title": headline, "link": article_link,
                    "published": published, "source": source,
                })

                st.markdown(f"""
                <div class="panel">
                    <div class="mini-label">{source}</div>
                    <div class="panel-title" style="margin-top:8px;">
                        {headline}
                    </div>
                    <div class="panel-subtitle" style="margin-top:8px;">
                        {published}
                    </div>
                    <a href="{article_link}" target="_blank"
                       style="color:#83b7ff;font-size:13px;">
                       Read original article ↗
                    </a>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("No news articles were returned. Try again later.")

        # RESEARCH SUMMARY
        st.markdown('<div class="section-heading">✦ Research desk summary</div>',
                    unsafe_allow_html=True)

        st.markdown(f"""
        <div class="panel">
            <div class="panel-title">What the available data tells us</div>
            <br>
            <div style="color:#c1cee3;line-height:1.9;font-size:14px;">
                • Latest available closing price: ₹{latest:,.2f}<br>
                • Price relative to 20-day average:
                {"Above" if latest > sma20 else "Below"}<br>
                • Technical trend: {technical_view}<br>
                • 21-day momentum:
                {f"{momentum:+.2f}%" if momentum is not None else "Insufficient data"}<br>
                • Annualised historical volatility:
                {f"{volatility:.2f}%" if volatility is not None else "Insufficient data"}
            </div>
            <br>
            <div class="panel-subtitle">
                This is an automated technical summary, not a complete
                fundamental company valuation or an AI-generated investment thesis.
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown(f"""
        <div class="panel">
            <div class="panel-title">📚 Research sources</div>
            <a href="https://finance.yahoo.com/quote/{symbol}/"
               target="_blank" style="color:#83b7ff;">
               Yahoo Finance — Market data ↗
            </a>
            <br><br>
            <a href="https://news.google.com/search?q={quote(symbol)}"
               target="_blank" style="color:#83b7ff;">
               Google News — News results ↗
            </a>
        </div>
        """, unsafe_allow_html=True)

        # DOWNLOADABLE, AUDITABLE RESEARCH REPORT
        st.markdown('<div class="section-heading">📄 Download research report</div>',
                    unsafe_allow_html=True)
        evidence_for_symbol = [
            item for item in load_evidence()
            if symbol.upper() in (
                str(item.get("claim", "")) + " " +
                str(item.get("passage", "")) + " " +
                str(item.get("source_title", ""))
            ).upper()
        ]
        saved_forecasts = load_forecasts(limit=200)
        matching_forecasts = (
            saved_forecasts[saved_forecasts["symbol"] == symbol]
            if not saved_forecasts.empty else saved_forecasts
        )
        latest_forecast = (
            matching_forecasts.iloc[0].to_dict()
            if not matching_forecasts.empty else {}
        )
        report_metrics = {
            "latest_close": latest,
            "daily_change_pct": change_percent,
            "sma20": sma20,
            "sma50": sma50,
            "momentum_21d_pct": momentum,
            "annualized_volatility_pct": volatility,
            "technical_view": technical_view,
            "market_data_date": (
                str(research_data.index[-1].date())
                if len(research_data.index) else "Not available"
            ),
        }
        report_articles, _report_news_summary = screen_news_articles(research_articles)
        research_pdf = generate_research_pdf(
            symbol, report_metrics, report_articles,
            evidence_for_symbol, latest_forecast,
        )
        st.download_button(
            "⬇️ Download source-linked research report (PDF)",
            data=research_pdf,
            file_name=f"SignalDesk_{symbol.replace('.', '_')}_Research_Report.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
        st.caption(
            "The report links to source headlines and labels them as unverified metadata. "
            "Only saved evidence passages appear as human-entered evidence; no article is "
            "represented as verified unless independently reviewed."
        )

        st.markdown('<div class="section-heading">🧠 AI research analyst</div>', unsafe_allow_html=True)
        research_ai_key = f"{symbol}|{report_metrics['market_data_date']}|{len(research_articles)}"
        if is_ai_configured():
            if st.button("Generate source-grounded AI research brief", key="generate_ai_research_brief"):
                with st.spinner("AI analyst is reviewing the supplied metrics and evidence..."):
                    try:
                        st.session_state["research_ai_brief"] = generate_research_brief({
                            "symbol": symbol,
                            "metrics": report_metrics,
                            "headlines": research_articles,
                            "evidence": evidence_for_symbol,
                            "forecast": latest_forecast,
                        })
                        st.session_state["research_ai_brief_key"] = research_ai_key
                        st.session_state.pop("research_ai_brief_error", None)
                    except AIProviderError as error:
                        st.session_state["research_ai_brief_error"] = str(error)
            if st.session_state.get("research_ai_brief_key") == research_ai_key:
                st.markdown(st.session_state.get("research_ai_brief", ""))
            if st.session_state.get("research_ai_brief_error"):
                st.warning(st.session_state["research_ai_brief_error"])
        else:
            st.info(
                "Connect an OpenAI API key to enable the AI research analyst. "
                "Add OPENAI_API_KEY in Streamlit Cloud → App settings → Secrets, "
                "or locally in .streamlit/secrets.toml. The key is never stored in this app."
            )

        st.caption(
            "Data may be delayed or incomplete. Technical indicators use historical "
            "prices and do not establish future performance. Educational research only."
        )

    st.button("← Back to Dashboard", key="back_to_dashboard_research", on_click=go_to_dashboard)

# -----------------------------------------
# AGENT DEBATE ROOM
# -----------------------------------------

elif st.session_state.active_page == "Agent Debate":

    st.markdown("""
    <div class="hero">
        <div class="hero-kicker">SIGNALDESK AI / INTELLIGENCE ARENA</div>
        <h1>Four perspectives.<br>One final verdict.</h1>
        <p>Compare transparent bullish, bearish and neutral technical perspectives.
        Each role explains the indicators behind its view; this is not an LLM-generated investment verdict.</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown(
        '<div class="section-heading">⚔️ Configure your debate</div>',
        unsafe_allow_html=True
    )

    with st.form("debate_form"):
        col1, col2 = st.columns([3, 1])

        with col1:
            debate_symbol = st.text_input(
                "Company / stock symbol",
                value=st.session_state.selected_stock or "RELIANCE.NS"
            )

        with col2:
            st.markdown("<div style='height:27px'></div>",
                        unsafe_allow_html=True)
            run_debate = st.form_submit_button(
                "Start Debate ⚡",
                use_container_width=True
            )

    if run_debate:
        if is_valid_ticker(debate_symbol):
            st.session_state.selected_stock = debate_symbol.strip().upper()
            st.session_state.debate_ready = True
            st.rerun()
        else:
            st.warning("Please enter a stock symbol.")

    symbol = st.session_state.selected_stock or "RELIANCE.NS"

    if "debate_ready" not in st.session_state:
        st.session_state.debate_ready = False

    if not st.session_state.debate_ready:
        st.info("Enter a stock symbol and click Start Debate to begin.")
    else:

        with st.spinner("Agents are analysing market evidence..."):
            data = get_chart_data(symbol)

        if data.empty or len(data) < 5:
            st.error("Insufficient market data for this debate.")
        else:
            close = data["Close"].dropna()

            latest = float(close.iloc[-1])
            sma20 = float(close.tail(20).mean())
            sma50 = float(close.tail(50).mean()) if len(close) >= 50 else None

            momentum = (
                (latest / float(close.iloc[-21]) - 1) * 100
                if len(close) > 21 else 0
            )

            daily_returns = close.pct_change().dropna()
            volatility = (
                float(daily_returns.tail(30).std() * (252 ** 0.5) * 100)
                if len(daily_returns) >= 2 else 0
            )

            # RULE-BASED AGENT SCORING
            bull_score = 0
            bear_score = 0

            if latest > sma20:
                bull_score += 2
            else:
                bear_score += 2

            if sma50 is not None:
                if latest > sma50:
                    bull_score += 2
                else:
                    bear_score += 2

            if momentum > 2:
                bull_score += 2
            elif momentum < -2:
                bear_score += 2

            if volatility > 35:
                bear_score += 1

            # BULL AGENT
            bull_points = []

            if latest > sma20:
                bull_points.append(
                    "The latest closing price is above its 20-day moving average."
                )

            if sma50 is not None and latest > sma50:
                bull_points.append(
                    "The price is also above its 50-day moving average."
                )

            if momentum > 0:
                bull_points.append(
                    f"Recent 21-day price momentum is positive at {momentum:.2f}%."
                )

            if not bull_points:
                bull_points.append(
                    "The available technical data does not show a strong bullish signal."
                )

            # BEAR AGENT
            bear_points = []

            if latest < sma20:
                bear_points.append(
                    "The latest closing price is below its 20-day moving average."
                )

            if sma50 is not None and latest < sma50:
                bear_points.append(
                    "The price is below its 50-day moving average."
                )

            if momentum < 0:
                bear_points.append(
                    f"Recent 21-day momentum is negative at {momentum:.2f}%."
                )

            if volatility > 35:
                bear_points.append(
                    f"Annualised historical volatility is elevated at {volatility:.2f}%."
                )

            if not bear_points:
                bear_points.append(
                    "No strong bearish technical signal was found in the selected indicators."
                )

            # NEUTRAL AGENT
            neutral_points = [
                f"Latest available closing price: ₹{latest:,.2f}.",
                f"20-day moving average: ₹{sma20:,.2f}.",
                f"21-day momentum: {momentum:+.2f}%.",
                f"Historical annualised volatility: {volatility:.2f}%.",
                "Technical indicators alone cannot establish company value or future returns."
            ]

            # Optional independent LLM agents; the rule-based scorecard remains separate.
            ai_debate_result = None
            ai_debate_error = None
            debate_cache_key = f"{symbol}|{latest:.6f}|{sma20:.6f}|{momentum:.3f}|{volatility:.3f}"
            if is_ai_configured():
                if st.session_state.get("debate_ai_cache_key") != debate_cache_key:
                    related_evidence = [
                        item for item in load_evidence()
                        if symbol.upper() in (
                            str(item.get("claim", "")) + " " +
                            str(item.get("passage", "")) + " " +
                            str(item.get("source_title", ""))
                        ).upper()
                    ][:8]
                    st.session_state.pop("debate_ai_result", None)
                    try:
                        with st.spinner("Bull, Bear and Neutral agents are analysing independently; the Judge is reviewing their arguments..."):
                            st.session_state["debate_ai_result"] = run_multi_agent_debate({
                                "symbol": symbol,
                                "metrics": {
                                    "latest_close": latest,
                                    "sma20": sma20,
                                    "sma50": sma50,
                                    "momentum_21d_pct": momentum,
                                    "annualized_volatility_pct": volatility,
                                    "technical_view": (
                                        "Positive technical trend" if latest > sma20
                                        else "Negative technical trend" if latest < sma20
                                        else "Mixed technical trend"
                                    ),
                                    "market_data_date": str(data.index[-1].date()),
                                },
                                "evidence": related_evidence,
                                "headlines": [],
                                "forecast": {},
                            })
                        st.session_state["debate_ai_cache_key"] = debate_cache_key
                        st.session_state.pop("debate_ai_error", None)
                    except AIProviderError as error:
                        st.session_state["debate_ai_error"] = str(error)
                        st.session_state["debate_ai_cache_key"] = debate_cache_key
                ai_debate_result = st.session_state.get("debate_ai_result")
                ai_debate_error = st.session_state.get("debate_ai_error")
                if st.button("↻ Re-run independent AI debate", key="rerun_ai_debate"):
                    st.session_state.pop("debate_ai_cache_key", None)
                    st.session_state.pop("debate_ai_result", None)
                    st.session_state.pop("debate_ai_error", None)
                    st.rerun()

            # JUDGE AGENT
            if bull_score > bear_score:
                verdict = "BULLISH"
                verdict_color = "#39d6a0"
                verdict_reason = "More of the selected technical indicators support a positive trend."
            elif bear_score > bull_score:
                verdict = "BEARISH"
                verdict_color = "#ff7185"
                verdict_reason = "More of the selected technical indicators support a negative trend."
            else:
                verdict = "NEUTRAL"
                verdict_color = "#f3c66b"
                verdict_reason = "The selected indicators do not show a clear directional advantage."

            # Debate confidence is not a calibrated probability.
            total_score = bull_score + bear_score
            if total_score:
                score_difference = abs(bull_score - bear_score)
                agreement = round(
                    50 + (score_difference / total_score) * 40
                )
            else:
                agreement = 50

            st.markdown(
                '<div class="section-heading">🤖 Meet your research roles</div>',
                unsafe_allow_html=True
            )

            agent_cols = st.columns(4)

            agents = [
                ("🐂", "BULL AGENT", "Looks for upside opportunities", "#39d6a0"),
                ("🐻", "BEAR AGENT", "Challenges the positive thesis", "#ff7185"),
                ("⚖️", "NEUTRAL AGENT", "Checks evidence objectively", "#f3c66b"),
                ("👑", "JUDGE AGENT", "Reviews both arguments", "#9c8bff")
            ]

            for col, agent in zip(agent_cols, agents):
                with col:
                    st.markdown(f"""
                    <div class="panel" style="min-height:155px;text-align:center;">
                        <div style="font-size:30px;">{agent[0]}</div>
                        <div style="font-size:13px;font-weight:800;
                                    color:{agent[3]};margin-top:10px;">
                            {agent[1]}
                        </div>
                        <div class="panel-subtitle" style="margin-top:8px;">
                            {agent[2]}
                        </div>
                        <div style="color:#39d6a0;font-size:11px;margin-top:12px;">
                            {"● OPENAI LLM" if ai_debate_result else "● RULE-BASED REVIEW"}
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

            st.markdown(
                '<div class="section-heading">💬 The debate</div>',
                unsafe_allow_html=True
            )

            tab1, tab2, tab3 = st.tabs([
                "🐂 Bull argument",
                "🐻 Bear argument",
                "⚖️ Neutral review"
            ])

            with tab1:
                st.markdown("""
                <div class="panel">
                    <div class="panel-title" style="color:#39d6a0;">
                        The Bull Agent's perspective
                    </div>
                    <div class="panel-subtitle">
                        Evidence that may support a positive price trend
                    </div>
                """, unsafe_allow_html=True)

                for point in bull_points:
                    st.markdown(f"🟢 {point}")

                st.markdown("</div>", unsafe_allow_html=True)

            with tab2:
                st.markdown("""
                <div class="panel">
                    <div class="panel-title" style="color:#ff7185;">
                        The Bear Agent's perspective
                    </div>
                    <div class="panel-subtitle">
                        Evidence that may indicate downside risk
                    </div>
                """, unsafe_allow_html=True)

                for point in bear_points:
                    st.markdown(f"🔴 {point}")

                st.markdown("</div>", unsafe_allow_html=True)

            with tab3:
                st.markdown("""
                <div class="panel">
                    <div class="panel-title" style="color:#f3c66b;">
                        The Neutral Agent's perspective
                    </div>
                    <div class="panel-subtitle">
                        Facts, limitations and uncertainties
                    </div>
                """, unsafe_allow_html=True)

                for point in neutral_points:
                    st.markdown(f"⚪ {point}")

                st.markdown("</div>", unsafe_allow_html=True)

            if ai_debate_result:
                st.markdown('<div class="section-heading">🧠 Independent AI agent reports</div>', unsafe_allow_html=True)
                ai_tab1, ai_tab2, ai_tab3 = st.tabs(["🐂 AI Bull", "🐻 AI Bear", "⚖️ AI Neutral"])
                with ai_tab1:
                    st.markdown(ai_debate_result["bull"])
                with ai_tab2:
                    st.markdown(ai_debate_result["bear"])
                with ai_tab3:
                    st.markdown(ai_debate_result["neutral"])
                st.markdown('<div class="section-heading">👑 Independent AI Judge synthesis</div>', unsafe_allow_html=True)
                st.markdown(ai_debate_result["judge"])
                st.caption(
                    "Four separate model responses were generated from the supplied price metrics "
                    "and saved evidence. They are AI-generated interpretations, not verified facts."
                )
            elif ai_debate_error:
                st.warning("AI debate unavailable: " + ai_debate_error)

            # JUDGE VERDICT
            st.markdown(
                '<div class="section-heading">📊 Rule-based technical scorecard</div>',
                unsafe_allow_html=True
            )

            st.markdown(f"""
            <div class="hero" style="border-color:{verdict_color};">
                <div class="hero-kicker">FINAL TECHNICAL CONCLUSION</div>
                <h1 style="color:{verdict_color};">{verdict}</h1>
                <p>{verdict_reason}</p>
                <div style="color:#ffffff;font-size:14px;margin-top:15px;">
                    Debate agreement indicator: <b>{agreement}%</b>
                </div>
            </div>
            """, unsafe_allow_html=True)

            v1, v2, v3 = st.columns(3)

            with v1:
                st.metric("Bull indicators", bull_score)

            with v2:
                st.metric("Bear indicators", bear_score)

            with v3:
                st.metric("Debate agreement", f"{agreement}%")

            if ai_debate_result:
                st.info(
                    "The scorecard above remains deterministic and rule-based. The separate AI "
                    "Judge synthesis is generated by an LLM from the supplied context. The "
                    "agreement indicator is not a calibrated probability."
                )
            else:
                st.warning(
                    "AI debate is not active. These perspectives are currently rule-based "
                    "technical analysis modules. Add an API key to enable independent LLM "
                    "agents. The agreement indicator is not a forecast probability or a "
                    "measure of calibrated confidence."
                )

            st.markdown("""
            <div class="panel">
                <div class="panel-title">📌 Judge's limitations</div>
                <div class="panel-subtitle" style="line-height:1.9;">
                    • This debate uses historical price indicators only.<br>
                    • It does not yet analyse company financial statements.<br>
                    • It does not verify news or rumours.<br>
                    • The final verdict is not a guarantee of future performance.<br>
                    • More evidence is required before forming a complete investment thesis.
                </div>
            </div>
            """, unsafe_allow_html=True)

    st.button("← Back to Dashboard", key="back_to_dashboard_debate", on_click=go_to_dashboard)

# -----------------------------------------
# FORECAST CENTRE
# -----------------------------------------

elif st.session_state.active_page == "Forecast Centre":

    st.markdown("""
    <div class="hero">
        <div class="hero-kicker">SIGNALDESK AI / FORECAST INTELLIGENCE</div>
        <h1>Forecast with<br>evidence.</h1>
        <p>Walk-forward historical testing estimates the chance of a positive
        return. Every backtest prediction is generated using only information
        that would have been available at that historical date.</p>
    </div>
    """, unsafe_allow_html=True)

    with st.form("forecast_form"):
        c1, c2 = st.columns([3, 1])
        with c1:
            forecast_symbol = st.text_input(
                "Stock symbol",
                value=st.session_state.selected_stock or "RELIANCE.NS"
            )
        with c2:
            horizon = st.selectbox(
                "Forecast horizon",
                ["1 Week", "4 Weeks", "3 Months"],
                index=["1 Week", "4 Weeks", "3 Months"].index(
                    st.session_state.get("forecast_horizon", "4 Weeks")
                )
            )
        generate_forecast = st.form_submit_button(
            "Run Forecast & Backtest ✦",
            use_container_width=True
        )

    if generate_forecast:
        if is_valid_ticker(forecast_symbol):
            st.session_state.selected_stock = forecast_symbol.strip().upper()
            st.session_state.forecast_horizon = horizon
            st.session_state.forecast_ready = True
            st.rerun()
        else:
            st.warning("Enter a stock symbol.")

    if "forecast_ready" not in st.session_state:
        st.session_state.forecast_ready = False
    if "forecast_horizon" not in st.session_state:
        st.session_state.forecast_horizon = "4 Weeks"

    if st.session_state.forecast_ready:
        symbol = st.session_state.selected_stock
        horizon = st.session_state.forecast_horizon
        days_map = {"1 Week": 5, "4 Weeks": 20, "3 Months": 60}
        forecast_days = days_map[horizon]

        with st.spinner("Downloading history and running chronological backtests..."):
            try:
                history = yf.Ticker(symbol).history(period="5y", auto_adjust=True)
                if history.empty:
                    raise ValueError("No price history was returned for this symbol.")
                close = history["Close"].dropna()
                results = run_walk_forward_forecast(close, forecast_days)
            except Exception as error:
                close = pd.Series(dtype=float)
                results = None
                forecast_error = str(error)

        if results is None:
            st.error("Forecast could not be generated: " + forecast_error)
            st.info(
                "Try a valid Yahoo Finance ticker with at least five years of "
                "usable daily history. Examples: RELIANCE.NS, TCS.NS, INFY.NS."
            )
        else:
            latest = float(close.iloc[-1])
            probability_up = results["probability_up"]
            if probability_up >= 0.55:
                direction, direction_color = "BULLISH", "#39d6a0"
            elif probability_up <= 0.45:
                direction, direction_color = "BEARISH", "#ff7185"
            else:
                direction, direction_color = "UNCERTAIN", "#f3c66b"

            forecast_save_key = f"{symbol}|{horizon}|{close.index[-1]}|{latest:.6f}"
            if st.session_state.get("last_saved_forecast_key") != forecast_save_key:
                save_forecast(symbol, horizon, direction, probability_up, latest, results)
                st.session_state.last_saved_forecast_key = forecast_save_key
                st.toast("Forecast saved to Forecast History.", icon="💾")

            st.markdown('<div class="section-heading">🔮 Current forecast</div>', unsafe_allow_html=True)
            a, b, c, d = st.columns(4)
            with a:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-name">MODEL DIRECTION</div>
                    <div class="metric-value" style="color:{direction_color};">{direction}</div>
                    <div class="metric-change neutral">{horizon}</div>
                </div>""", unsafe_allow_html=True)
            with b:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-name">ESTIMATED CHANCE OF UP MOVE</div>
                    <div class="metric-value">{probability_up * 100:.1f}%</div>
                    <div class="metric-change neutral">Model output, not certainty</div>
                </div>""", unsafe_allow_html=True)
            with c:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-name">LATEST AVAILABLE CLOSE</div>
                    <div class="metric-value">₹{latest:,.2f}</div>
                    <div class="metric-change neutral">Yahoo Finance adjusted data</div>
                </div>""", unsafe_allow_html=True)
            with d:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-name">OUT-OF-SAMPLE BRIER</div>
                    <div class="metric-value">{results["brier_score"]:.3f}</div>
                    <div class="metric-change neutral">Lower is better; 0 is perfect</div>
                </div>""", unsafe_allow_html=True)

            st.markdown('<div class="section-heading">🧪 Historical validation</div>', unsafe_allow_html=True)
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Test predictions", results["test_count"])
            m2.metric("Directional accuracy", f'{results["accuracy"] * 100:.1f}%')
            m3.metric("Baseline Brier", f'{results["baseline_brier"]:.3f}')
            brier_delta = results["brier_score"] - results["baseline_brier"]
            m4.metric("Brier vs baseline", f'{brier_delta:+.3f}', delta=f'{"Better" if brier_delta < 0 else "Worse"} than baseline', delta_color="inverse")
            skill = (
                1 - results["brier_score"] / results["baseline_brier"]
                if results["baseline_brier"] > 0 else np.nan
            )
            st.metric("Brier skill vs baseline", f"{skill * 100:.1f}%" if np.isfinite(skill) else "N/A")

            st.caption(
                f"Historical positive-outcome rate in the test sample: "
                f'{results["base_rate"] * 100:.1f}%. Test predictions: '
                f'{results["test_count"]}. The baseline predicts this same '
                "historical base rate for every test case."
            )

            st.markdown('<div class="section-heading">📈 Recent price history</div>', unsafe_allow_html=True)
            st.line_chart(close.tail(180), use_container_width=True)

            st.markdown('<div class="section-heading">🧠 How to interpret this result</div>', unsafe_allow_html=True)
            if results["brier_score"] < results["baseline_brier"]:
                st.success("The model scored better than the simple historical base-rate benchmark on this test sample.")
            else:
                st.warning("The model did not beat the simple historical base-rate benchmark on this test sample. Treat its current probability cautiously.")
            st.write(
                "The model uses 5-, 20- and 60-session momentum, 20-session "
                "volatility and the 20/50-session moving-average gap. It "
                "estimates the probability that the adjusted closing price "
                f"will be higher after {forecast_days} trading sessions."
            )
            st.write(
                "Brier score measures the squared error of probability "
                "forecasts against outcomes. Zero is perfect; lower is better. "
                "Directional accuracy alone does not measure probability quality."
            )

            st.markdown("""
            <div class="panel">
                <div class="panel-title">⚠️ Model limitations and safeguards</div>
                <div class="panel-subtitle" style="line-height:1.9;">
                    • This is a quantitative historical-price model, not an AI guarantee.<br>
                    • Backtesting is chronological: each test prediction uses only matured past outcomes.<br>
                    • The test sample is limited and market regimes can change.<br>
                    • The probability is a model estimate and may be poorly calibrated on new market conditions.<br>
                    • It does not yet incorporate verified company filings or news evidence.<br>
                    • No investment recommendation or guaranteed return is provided.
                </div>
            </div>
            """, unsafe_allow_html=True)

            st.caption(
                "Data source: Yahoo Finance historical adjusted prices. "
                "Historical results do not guarantee future performance. "
                "Educational research only."
            )
    else:
        st.info("Choose a stock and horizon, then run the forecast and historical backtest.")

    st.button("← Back to Dashboard", key="back_to_dashboard_forecast", on_click=go_to_dashboard)

elif st.session_state.active_page == "News Verification":

    st.markdown("## 🛡️ News Verification Room")
    st.markdown(
        "Screen financial headlines for suspicious wording, "
        "repeated claims and weak source diversity."
    )

    st.info(
        "This is an automated screening tool. A flagged headline "
        "is not necessarily false, and an unflagged headline "
        "is not necessarily true."
    )

    with st.form("news_verification_form"):
        news_symbol = st.text_input(
            "Company name or stock symbol",
            value=st.session_state.get("selected_stock", "RELIANCE.NS")
        ).strip()

        news_search = st.form_submit_button(
            "🔍 Scan Financial News",
            use_container_width=True
        )

    if news_search:

        if not news_symbol:
            st.warning("Please enter a company name or stock symbol.")

        else:
            st.session_state.news_scan_symbol = news_symbol
            st.session_state.news_scan_ready = True

    if st.session_state.get("news_scan_ready", False):

        symbol = st.session_state.news_scan_symbol

        st.markdown("---")
        st.subheader(f"News scan: {symbol}")

        news_url = (
            "https://news.google.com/rss/search?q="
            + quote(f"{symbol} stock finance company")
            + "&hl=en-IN&gl=IN&ceid=IN:en"
        )

        with st.spinner("Collecting and screening headlines..."):
            news_feed = feedparser.parse(news_url)
            articles = news_feed.entries[:20]

        if not articles:
            st.warning(
                "No news articles were found. Try another company "
                "name or stock symbol."
            )

        else:
            source_articles = []
            for article in articles:
                source_info = article.get("source", {})
                source_articles.append({
                    "title": article.get("title", "Untitled article"),
                    "source": source_info.get("title", "Publisher not identified"),
                    "link": article.get("link", ""),
                    "published": article.get("published", ""),
                })

            reviewed_articles, screening_summary = screen_news_articles(source_articles)
            total_articles = screening_summary["articles_scanned"]
            flagged_articles = [
                article for article in reviewed_articles if article["flags"]
            ]
            unique_sources = screening_summary["unique_domains"]

            col1, col2, col3, col4, col5 = st.columns(5)

            col1.metric("Articles scanned", total_articles)
            col2.metric("Flagged for review", len(flagged_articles))
            col3.metric("Unique domains", unique_sources)
            col4.metric("Top-domain share", f"{screening_summary['top_domain_share'] * 100:.0f}%")
            col5.metric("Largest 24h cluster", screening_summary["max_24h_publication_cluster"])
            st.caption(
                f"Publisher-domain diversity: {screening_summary['source_diversity'] * 100:.1f}%. "
                f"Publication burst detected: {'Yes' if screening_summary['publication_burst_detected'] else 'No'}. "
                "These are observable pattern indicators, not a credibility score or proof of coordination."
            )

            if len(reviewed_articles) >= 4 and screening_summary["top_domain_share"] >= 0.5:
                st.warning(
                    f"Source concentration alert: {screening_summary['top_domain']} "
                    f"accounts for {screening_summary['top_domain_share'] * 100:.0f}% "
                    "of scanned stories. Seek independent primary and secondary sources."
                )
            if screening_summary["publication_burst_detected"]:
                st.warning(
                    "Publication burst alert: several stories appeared within 24 hours. "
                    "This can reflect breaking news or coordinated amplification; investigate before concluding."
                )

            st.markdown("---")
            st.subheader("📊 Screening summary")

            if flagged_articles:
                st.warning(
                    f"{len(flagged_articles)} article(s) need "
                    "additional human verification."
                )
            else:
                st.success(
                    "No screening rules were triggered. "
                    "Independent verification is still required."
                )

            if unique_sources <= 1:
                st.warning(
                    "Low source diversity: the scan found news "
                    "from only one unique domain."
                )

            st.markdown("---")
            st.subheader("📰 Reviewed headlines")

            for index, article in enumerate(
                reviewed_articles, start=1
            ):

                with st.container(border=True):

                    st.markdown(
                        f"**{index}. {article['headline']}**"
                    )

                    st.caption(
                        f"Publisher: {article['source']} | "
                        f"Domain: {article['domain'] or 'Unknown'} | "
                        f"Published: {article['published']}"
                    )

                    if article["flags"]:
                        st.error("⚠️ Review required")

                        for flag in article["flags"]:
                            st.write(f"• {flag}")
                    else:
                        st.success(
                            "No screening rule triggered"
                        )

                    if article["link"]:
                        st.markdown(
                            f"[Read original article]({article['link']})"
                        )

            st.markdown("---")
            st.subheader("🧠 AI-assisted news claim triage")
            related_news_evidence = [
                item for item in load_evidence()
                if symbol.upper() in (
                    str(item.get("claim", "")) + " " +
                    str(item.get("passage", "")) + " " +
                    str(item.get("source_title", ""))
                ).upper()
            ][:8]
            news_ai_key = f"{symbol}|{len(reviewed_articles)}|{screening_summary['articles_scanned']}"
            if is_ai_configured():
                if st.button("Analyse headline claims against saved evidence", key="run_ai_news_review"):
                    with st.spinner("AI analyst is comparing headline claims with the evidence you saved..."):
                        try:
                            st.session_state["news_ai_review"] = generate_news_review({
                                "symbol": symbol,
                                "metrics": {},
                                "headlines": [
                                    {
                                        **article,
                                        "title": article.get("headline", ""),
                                        "flags": article.get("flags", []),
                                    }
                                    for article in reviewed_articles
                                ],
                                "screening_summary": screening_summary,
                                "evidence": related_news_evidence,
                                "forecast": {},
                            })
                            st.session_state["news_ai_review_key"] = news_ai_key
                            st.session_state.pop("news_ai_review_error", None)
                        except AIProviderError as error:
                            st.session_state["news_ai_review_error"] = str(error)
                if st.session_state.get("news_ai_review_key") == news_ai_key:
                    st.markdown(st.session_state.get("news_ai_review", ""))
                if st.session_state.get("news_ai_review_error"):
                    st.warning(st.session_state["news_ai_review_error"])
            else:
                st.info(
                    "Add OPENAI_API_KEY to Streamlit Secrets to enable AI claim triage. "
                    "Without an API key, this page continues to use transparent screening rules."
                )

            st.markdown("---")
            st.subheader("🔎 Verification checklist")

            st.write(
                "Before accepting a financial claim, a researcher "
                "should:"
            )

            st.write("1. Find the original company announcement or filing.")
            st.write("2. Check whether independent publishers report the same claim.")
            st.write("3. Verify the publication date and original context.")
            st.write("4. Separate confirmed facts from allegations and opinions.")
            st.write("5. Reject unsupported claims until reliable evidence is found.")

            st.caption(
                "Screening combines promotional wording, near-duplicate headlines, "
                "publisher-domain concentration and publication-time bursts. "
                "It does not verify article contents, identify beneficial ownership, "
                "or prove coordinated manipulation. A breaking-news event can also "
                "produce a legitimate publication burst."
            )

elif st.session_state.active_page == "Evidence Centre":

    st.markdown("## 📚 Evidence Centre")
    st.markdown(
        "Record financial claims, attach source documents "
        "and assess the strength of supporting evidence."
    )

    st.info(
        "A source link alone does not prove a claim. "
        "Review the original document and relevant passage."
    )

    # Records are loaded from SQLite below, rather than kept only in session state.

    st.subheader("➕ Add a new evidence record")

    with st.form("evidence_record_form"):

        claim = st.text_area(
            "Financial claim",
            placeholder="Example: The company reported higher revenue..."
        )

        source_title = st.text_input(
            "Source or document title",
            placeholder="Example: Quarterly results announcement"
        )

        source_url = st.text_input(
            "Original source URL",
            placeholder="https://..."
        )

        passage = st.text_area(
            "Supporting passage or relevant excerpt",
            placeholder="Paste the exact passage that supports the claim."
        )

        evidence_type = st.selectbox(
            "Evidence type",
            [
                "Company filing",
                "Official company announcement",
                "Regulatory document",
                "Financial news",
                "Research report",
                "Other"
            ]
        )

        evidence_status = st.selectbox(
            "Evidence assessment",
            [
                "Not reviewed",
                "Supports the claim",
                "Partially supports the claim",
                "Contradicts the claim",
                "Insufficient evidence"
            ]
        )

        submitted = st.form_submit_button(
            "➕ Save Evidence",
            use_container_width=True
        )

    if submitted:

        if not claim.strip():
            st.error("Please enter a financial claim.")

        elif not source_title.strip():
            st.error("Please enter the source title.")

        elif not is_valid_source_url(source_url):
            st.error("Please enter a valid source URL.")

        elif not passage.strip():
            st.error("Please add the relevant source passage.")

        else:

            record = {
                "claim": claim.strip(),
                "source_title": source_title.strip(),
                "source_url": source_url.strip(),
                "passage": passage.strip(),
                "evidence_type": evidence_type,
                "status": evidence_status
            }

            record["id"] = save_evidence(record)

            st.success("Evidence record saved to the research library!")
            st.rerun()

    st.markdown("---")

    st.subheader("📂 Evidence Library")

    records = load_evidence()

    total = len(records)

    supported = sum(
        1 for item in records
        if item["status"] == "Supports the claim"
    )

    contradicted = sum(
        1 for item in records
        if item["status"] == "Contradicts the claim"
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("Total records", total)
    col2.metric("Supporting records", supported)
    col3.metric("Contradicting records", contradicted)

    if not records:

        st.info(
            "Your evidence library is empty. "
            "Add your first claim and its supporting source above."
        )

    else:

        search_term = st.text_input(
            "Search evidence",
            placeholder="Search claims or source titles..."
        )

        filtered_records = [
            item for item in records
            if search_term.lower() in (
                item["claim"] + " " + item["source_title"]
            ).lower()
        ]

        for index, item in enumerate(filtered_records):

            with st.expander(
                f"{index + 1}. {item['claim']}"
            ):

                st.markdown(f"**Source:** {item['source_title']}")

                st.markdown(f"**Type:** {item['evidence_type']}")

                st.markdown(f"**Assessment:** {item['status']}")

                st.markdown("**Relevant passage:**")

                st.write(item["passage"])

                st.markdown(
                    f"[Open original source]({item['source_url']})"
                )
                if st.button("Delete this record", key=f"delete_evidence_{item['id']}"):
                    delete_evidence(item["id"])
                    st.rerun()

        if st.button(
            "🗑️ Clear Evidence Library",
            type="secondary"
        ):

            clear_evidence()
            st.success("Evidence library cleared.")
            st.rerun()

    st.markdown("---")

    st.caption(
        "Evidence is stored in a local SQLite database. Hosted app filesystems may be ephemeral; "
        "configure a persistent volume or managed database for guaranteed retention. "
        "Assessments are user-entered and are not independently verified."
    )

elif st.session_state.active_page == "Paper Portfolio":

    st.markdown("## 💼 Paper Portfolio")
    st.markdown(
        "Practice investment decisions using virtual money. "
        "No real trades or payments are made."
    )

    # Initialize portfolio
    if "paper_cash" not in st.session_state:
        st.session_state.paper_cash = 1000000.0

    if "paper_positions" not in st.session_state:
        st.session_state.paper_positions = {}

    if "paper_transactions" not in st.session_state:
        st.session_state.paper_transactions = []

    INITIAL_CAPITAL = 1000000.0

    # Fetch latest available market price
    def get_paper_price(symbol):

        try:
            ticker = yf.Ticker(symbol)
            history = ticker.history(period="5d")

            if history.empty:
                return None

            return float(history["Close"].dropna().iloc[-1])

        except Exception:
            return None

    # Calculate portfolio value
    positions = st.session_state.paper_positions
    cash = st.session_state.paper_cash

    total_invested = 0.0
    current_holdings_value = 0.0

    portfolio_rows = []

    for symbol, details in positions.items():

        quantity = details["quantity"]
        average_price = details["average_price"]

        current_price = get_paper_price(symbol)

        if current_price is None:
            current_price = average_price

        invested = quantity * average_price
        current_value = quantity * current_price
        profit_loss = current_value - invested

        total_invested += invested
        current_holdings_value += current_value

        portfolio_rows.append({
            "Symbol": symbol,
            "Quantity": quantity,
            "Average Buy Price": round(average_price, 2),
            "Latest Price": round(current_price, 2),
            "Current Value": round(current_value, 2),
            "P/L": round(profit_loss, 2)
        })

    total_portfolio_value = cash + current_holdings_value

    total_profit_loss = (
        total_portfolio_value - INITIAL_CAPITAL
    )

    # Portfolio overview
    st.subheader("📊 Portfolio Overview")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Portfolio Value",
        f"₹{total_portfolio_value:,.2f}"
    )

    col2.metric(
        "Available Cash",
        f"₹{cash:,.2f}"
    )

    col3.metric(
        "Total Profit / Loss",
        f"₹{total_profit_loss:,.2f}",
        delta=f"{(total_profit_loss / INITIAL_CAPITAL) * 100:.2f}%"
    )

    st.caption(
        "Starting virtual capital: ₹10,00,000. "
        "Prices are indicative and may be delayed."
    )

    st.markdown("---")

    # Buy and sell
    st.subheader("🔄 Place Paper Trade")

    trade_tab_buy, trade_tab_sell = st.tabs(
        ["🟢 Buy", "🔴 Sell"]
    )

    with trade_tab_buy:

        with st.form("paper_buy_form"):

            buy_symbol = st.text_input(
                "Stock symbol",
                value=st.session_state.get(
                    "selected_stock", "RELIANCE.NS"
                )
            ).strip().upper()

            buy_quantity = st.number_input(
                "Quantity to buy",
                min_value=1,
                max_value=100000,
                value=1,
                step=1
            )

            buy_clicked = st.form_submit_button(
                "Buy with Virtual Money",
                use_container_width=True
            )

        if buy_clicked:

            buy_price = get_paper_price(buy_symbol) if is_valid_ticker(buy_symbol) else None

            if buy_price is None:
                st.error(
                    "The ticker is invalid or a market price is unavailable. "
                    "Check the symbol and try again."
                )

            else:

                trade_cost = buy_price * buy_quantity

                current_position = positions.get(
                    buy_symbol,
                    {
                        "quantity": 0,
                        "average_price": 0.0
                    }
                )

                current_position_value = (
                    current_position["quantity"]
                    * current_position["average_price"]
                )

                # Maximum 20% of starting capital in one stock
                maximum_position = INITIAL_CAPITAL * 0.20

                new_position_value = (
                    current_position_value + trade_cost
                )

                if trade_cost > cash:

                    st.error("Not enough virtual cash.")

                elif new_position_value > maximum_position:

                    st.error(
                        "Trade rejected: maximum position size "
                        "is 20% of starting virtual capital."
                    )

                else:

                    old_quantity = current_position["quantity"]

                    old_average = current_position["average_price"]

                    new_quantity = old_quantity + buy_quantity

                    new_average = (
                        (old_quantity * old_average + trade_cost)
                        / new_quantity
                    )

                    positions[buy_symbol] = {
                        "quantity": new_quantity,
                        "average_price": new_average
                    }

                    st.session_state.paper_cash -= trade_cost

                    st.session_state.paper_transactions.append({
                        "Action": "BUY",
                        "Symbol": buy_symbol,
                        "Quantity": buy_quantity,
                        "Price": round(buy_price, 2),
                        "Value": round(trade_cost, 2)
                    })
                    save_portfolio(st.session_state.paper_cash, positions, st.session_state.paper_transactions)

                    st.success(
                        f"Paper buy completed: {buy_quantity} "
                        f"shares of {buy_symbol}."
                    )

                    st.rerun()

    with trade_tab_sell:

        available_symbols = list(positions.keys())

        if not available_symbols:

            st.info("You do not have any stocks to sell.")

        else:

            with st.form("paper_sell_form"):

                sell_symbol = st.selectbox(
                    "Choose a holding",
                    available_symbols
                )

                maximum_quantity = positions[sell_symbol]["quantity"]

                sell_quantity = st.number_input(
                    "Quantity to sell",
                    min_value=1,
                    max_value=int(maximum_quantity),
                    value=1,
                    step=1
                )

                sell_clicked = st.form_submit_button(
                    "Sell with Virtual Money",
                    use_container_width=True
                )

            if sell_clicked:

                sell_price = get_paper_price(sell_symbol)

                if sell_price is None:

                    st.error("Could not retrieve the latest price.")

                else:

                    sale_value = sell_price * sell_quantity

                    positions[sell_symbol]["quantity"] -= sell_quantity

                    st.session_state.paper_cash += sale_value

                    st.session_state.paper_transactions.append({
                        "Action": "SELL",
                        "Symbol": sell_symbol,
                        "Quantity": sell_quantity,
                        "Price": round(sell_price, 2),
                        "Value": round(sale_value, 2)
                    })

                    if positions[sell_symbol]["quantity"] == 0:
                        del positions[sell_symbol]

                    save_portfolio(st.session_state.paper_cash, positions, st.session_state.paper_transactions)
                    st.success("Paper sell completed!")

                    st.rerun()

    st.markdown("---")

    # Holdings table
    st.subheader("📦 Your Holdings")

    if portfolio_rows:

        holdings_df = pd.DataFrame(portfolio_rows)

        st.dataframe(
            holdings_df,
            use_container_width=True,
            hide_index=True
        )

        st.subheader("📈 Portfolio Allocation")

        allocation_df = pd.DataFrame({
            "Asset": [
                "Available Cash"
            ] + [
                row["Symbol"] for row in portfolio_rows
            ],
            "Value": [
                cash
            ] + [
                row["Current Value"] for row in portfolio_rows
            ]
        })

        st.bar_chart(
            allocation_df.set_index("Asset")
        )

    else:

        st.info(
            "Your portfolio is empty. "
            "Use the Buy tab to place your first paper trade."
        )

    st.markdown("---")

    # Transaction history
    st.subheader("🧾 Transaction History")

    transactions = st.session_state.paper_transactions

    if transactions:

        transaction_df = pd.DataFrame(transactions)

        st.dataframe(
            transaction_df,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("No paper trades have been placed yet.")

    st.markdown("---")

    # Reset portfolio
    with st.expander("⚙️ Portfolio Settings"):

        st.warning(
            "Resetting will permanently clear your current "
            "paper holdings and transaction history for this session."
        )

        confirm_reset = st.checkbox(
            "I understand and want to reset my paper portfolio."
        )

        if st.button("Reset Paper Portfolio"):

            if confirm_reset:

                st.session_state.paper_cash = INITIAL_CAPITAL
                st.session_state.paper_positions = {}
                st.session_state.paper_transactions = []
                save_portfolio(st.session_state.paper_cash, st.session_state.paper_positions, st.session_state.paper_transactions)

                st.success("Paper portfolio reset successfully.")

                st.rerun()

            else:

                st.error("Please confirm before resetting.")

    st.caption(
        "Educational simulation only. No real orders are placed. "
        "Market prices may be delayed. Portfolio data is stored "
        "in the local SQLite database. Hosted app filesystems may be temporary; use a persistent volume for long-term retention."
    )

elif st.session_state.active_page == "Risk Manager":

    st.markdown("## 🛡️ Risk Manager")
    st.markdown(
        "Monitor portfolio exposure, volatility, drawdown "
        "and potential losses under market stress."
    )

    st.info(
        "Risk estimates are historical and illustrative. "
        "They do not predict or guarantee future losses."
    )

    # Portfolio settings
    INITIAL_CAPITAL = 1000000.0

    if "paper_cash" not in st.session_state:
        st.session_state.paper_cash = INITIAL_CAPITAL

    if "paper_positions" not in st.session_state:
        st.session_state.paper_positions = {}

    positions = st.session_state.paper_positions
    cash = st.session_state.paper_cash

    # Risk limits
    st.subheader("⚙️ Risk Limits")

    col1, col2 = st.columns(2)

    with col1:
        max_stock_exposure = st.number_input(
            "Maximum single-stock exposure (%)",
            min_value=5,
            max_value=100,
            value=20
        )

    with col2:
        stress_loss = st.selectbox(
            "Stress test scenario",
            [-5, -10, -15, -20, -30],
            index=1,
            format_func=lambda x: f"{x}% market fall"
        )

    st.markdown("---")

    # Retrieve holdings and prices
    risk_rows = []
    risk_return_series = {}
    total_holdings_value = 0.0

    for symbol, details in positions.items():

        quantity = details["quantity"]
        average_price = details["average_price"]

        try:

            history = yf.Ticker(symbol).history(period="1y")

            if history.empty:
                current_price = average_price
                daily_returns = pd.Series(dtype=float)

            else:

                current_price = float(
                    history["Close"].dropna().iloc[-1]
                )

                daily_returns = (
                    history["Close"].dropna().pct_change().dropna()
                )

        except Exception:

            current_price = average_price
            daily_returns = pd.Series(dtype=float)

        if not daily_returns.empty:
            risk_return_series[symbol] = daily_returns.rename(symbol)

        market_value = quantity * current_price

        total_holdings_value += market_value

        volatility = (
            float(daily_returns.std() * (252 ** 0.5) * 100)
            if len(daily_returns) > 1 else 0.0
        )

        risk_rows.append({
            "Symbol": symbol,
            "Quantity": quantity,
            "Market Value": market_value,
            "Average Price": average_price,
            "Current Price": current_price,
            "Volatility (%)": volatility
        })

    total_value = cash + total_holdings_value

    # Portfolio overview
    st.subheader("📊 Portfolio Risk Overview")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Portfolio Value",
        f"₹{total_value:,.2f}"
    )

    col2.metric(
        "Invested Amount",
        f"₹{total_holdings_value:,.2f}"
    )

    col3.metric(
        "Cash Allocation",
        f"{(cash / total_value * 100) if total_value else 0:.1f}%"
    )

    # Exposure table
    st.markdown("---")
    st.subheader("📦 Stock Exposure")

    if risk_rows:

        risk_df = pd.DataFrame(risk_rows)

        risk_df["Exposure (%)"] = (
            risk_df["Market Value"] / total_value * 100
            if total_value else 0
        )

        risk_df["Unrealized P/L"] = (
            risk_df["Market Value"]
            - risk_df["Quantity"] * risk_df["Average Price"]
        )

        st.dataframe(
            risk_df.round(2),
            use_container_width=True,
            hide_index=True
        )

        # Weighted historical portfolio risk and cross-holding relationships.
        if risk_return_series:
            aligned_returns = pd.concat(risk_return_series.values(), axis=1).dropna()
            if not aligned_returns.empty:
                weights = {
                    row["Symbol"]: row["Market Value"] / total_holdings_value
                    for _, row in risk_df.iterrows()
                }
                weighted_returns = sum(
                    aligned_returns[symbol] * weights.get(symbol, 0.0)
                    for symbol in aligned_returns.columns
                )
                synthetic_equity = (1 + weighted_returns).cumprod() * 100.0
                portfolio_stats = calculate_return_metrics(synthetic_equity)
                if portfolio_stats:
                    st.markdown("---")
                    st.subheader("🧮 Portfolio risk statistics")
                    r1, r2, r3, r4 = st.columns(4)
                    r1.metric("Annualised volatility", f"{portfolio_stats['annualized_volatility'] * 100:.1f}%")
                    r2.metric("Historical max drawdown", f"{portfolio_stats['max_drawdown'] * 100:.1f}%")
                    r3.metric("Daily 95% VaR", f"{portfolio_stats['daily_var_95'] * 100:.2f}%")
                    r4.metric("Daily 95% expected shortfall", f"{portfolio_stats['daily_expected_shortfall_95'] * 100:.2f}%")
                    st.caption(
                        "Portfolio return series uses the current market-value weights applied to overlapping daily returns. "
                        "It is a static-weight historical approximation, not a reconstructed account performance series."
                    )
            if len(risk_return_series) > 1:
                st.subheader("🔗 Historical return correlation")
                correlation = pd.concat(risk_return_series.values(), axis=1).dropna().corr()
                st.dataframe(correlation.style.format("{:.2f}"), use_container_width=True)
                st.caption("Correlation is calculated from overlapping daily returns. High correlation can reduce diversification.")

        # Concentration warnings
        st.subheader("⚠️ Concentration Checks")

        for _, row in risk_df.iterrows():

            if row["Exposure (%)"] > max_stock_exposure:

                st.error(
                    f"{row['Symbol']} exposure is "
                    f"{row['Exposure (%)']:.1f}%, above your "
                    f"{max_stock_exposure}% limit."
                )

            else:

                st.success(
                    f"{row['Symbol']} exposure is within your "
                    "single-stock limit."
                )

        st.caption(
            "Sector exposure is not calculated automatically in this "
            "version because reliable sector classification has not "
            "yet been connected."
        )

        # Portfolio historical drawdown
        st.markdown("---")
        st.subheader("📉 Historical Drawdown")

        drawdown_values = []

        for symbol, details in positions.items():

            try:

                history = yf.Ticker(symbol).history(period="1y")

                if not history.empty:

                    close = history["Close"].dropna()

                    normalized = (
                        close / close.iloc[0]
                    ) * details["quantity"] * details["average_price"]

                    drawdown_values.append(
                        normalized.rename(symbol)
                    )

            except Exception:
                pass

        if drawdown_values:

            combined = pd.concat(
                drawdown_values,
                axis=1
            ).dropna(how="all")

            historical_portfolio = combined.sum(axis=1)

            running_peak = historical_portfolio.cummax()

            drawdown = (
                (historical_portfolio - running_peak)
                / running_peak
            ) * 100

            maximum_drawdown = float(drawdown.min())

            st.metric(
                "Estimated Maximum Drawdown",
                f"{maximum_drawdown:.2f}%"
            )

            st.line_chart(drawdown.rename("Drawdown (%)"))

            st.caption(
                "This is an illustrative holdings-only historical "
                "drawdown. It does not reconstruct the exact portfolio "
                "history or include past cash flows and trade dates."
            )

        else:

            st.info(
                "Historical drawdown will appear when price history "
                "is available for your holdings."
            )

        # Stress testing
        st.markdown("---")
        st.subheader("🌪️ Portfolio Stress Test")

        estimated_loss = (
            total_holdings_value * abs(stress_loss) / 100
        )

        stressed_value = total_value - estimated_loss

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Scenario",
            f"{stress_loss}%"
        )

        col2.metric(
            "Estimated Loss",
            f"₹{estimated_loss:,.2f}"
        )

        col3.metric(
            "Stressed Portfolio Value",
            f"₹{stressed_value:,.2f}"
        )

        st.caption(
            "Assumes all current holdings fall by the same percentage. "
            "Cash is assumed unchanged. This is not a prediction."
        )

        # Risk alerts
        st.markdown("---")
        st.subheader("🚨 Risk Alerts")

        high_volatility = risk_df[
            risk_df["Volatility (%)"] > 40
        ]

        if not high_volatility.empty:

            for _, row in high_volatility.iterrows():

                st.warning(
                    f"{row['Symbol']} has annualized historical "
                    f"volatility of {row['Volatility (%)']:.1f}%."
                )

        else:

            st.success(
                "No holdings crossed the 40% historical volatility "
                "screening threshold."
            )

    else:

        st.info(
            "Your paper portfolio is empty. Place a paper trade "
            "to activate portfolio risk analysis."
        )

        st.markdown("---")
        st.subheader("🧪 Example Stress Scenarios")

        st.write("The risk engine will analyse:")

        st.write("- Stock concentration")
        st.write("- Historical volatility")
        st.write("- Maximum drawdown")
        st.write("- Market declines of 5%, 10%, 15%, 20% and 30%")

    st.markdown("---")

    st.subheader("📋 Risk Management Rules")

    st.write(
        "1. Keep single-stock exposure within your selected limit."
    )

    st.write(
        "2. Monitor the portfolio's historical volatility."
    )

    st.write(
        "3. Review drawdown before increasing exposure."
    )

    st.write(
        "4. Stress-test holdings before making a paper trade."
    )

    st.write(
        "5. Never interpret historical performance as a guarantee "
        "of future results."
    )

    st.caption(
        "SignalDesk AI Risk Manager | Educational simulation only. "
        "Sector concentration is not calculated because reliable sector classification is not connected."
    )

elif st.session_state.active_page == "Forecast History":

    st.markdown("""
    <div class="hero">
        <div class="hero-kicker">SIGNALDESK AI / MODEL AUDIT TRAIL</div>
        <h1>Forecast History.</h1>
        <p>Review saved forecasts, compare model outputs and inspect the evidence behind past runs.</p>
    </div>
    """, unsafe_allow_html=True)

    history_df = load_forecasts()
    if history_df.empty:
        st.info("No forecasts have been saved yet. Run a forecast in Forecast Centre to start your history.")
    else:
        history_df["created_at"] = pd.to_datetime(history_df["created_at"], errors="coerce", utc=True)
        display_df = history_df.rename(columns={
            "created_at": "Run time (UTC)",
            "symbol": "Symbol",
            "horizon": "Horizon",
            "direction": "Model direction",
            "probability_up": "Chance of up move",
            "accuracy": "Backtest accuracy",
            "brier_score": "Brier score",
            "baseline_brier": "Baseline Brier",
            "test_count": "Test predictions",
            "latest_close": "Latest close (₹)",
        })
        st.metric("Saved forecasts", len(display_df))
        symbols = ["All"] + sorted(display_df["Symbol"].dropna().unique().tolist())
        selected_symbol = st.selectbox("Filter by stock", symbols)
        filtered_df = display_df if selected_symbol == "All" else display_df[display_df["Symbol"] == selected_symbol]
        table_df = filtered_df[[
            "Run time (UTC)", "Symbol", "Horizon", "Model direction",
            "Chance of up move", "Backtest accuracy", "Brier score",
            "Baseline Brier", "Test predictions", "Latest close (₹)"
        ]].copy()
        table_df["Chance of up move"] *= 100
        table_df["Backtest accuracy"] *= 100
        st.dataframe(
            table_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Chance of up move": st.column_config.NumberColumn(format="%.1f%%"),
                "Backtest accuracy": st.column_config.NumberColumn(format="%.1f%%"),
                "Latest close (₹)": st.column_config.NumberColumn(format="₹%.2f"),
            }
        )
        chart_df = pd.DataFrame({
            "Chance of up move (%)": filtered_df["Chance of up move"].to_numpy() * 100
        }, index=filtered_df["Run time (UTC)"])
        st.line_chart(chart_df.sort_index(), use_container_width=True)
        csv_bytes = filtered_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇️ Download forecast history (CSV)",
            data=csv_bytes,
            file_name="signaldesk_forecast_history.csv",
            mime="text/csv",
            use_container_width=True,
        )
        st.caption("Saved model outputs are historical records, not evidence that a forecast was correct. Outcome tracking and matured forecast scoring are separate future work.")

    st.button("← Back to Dashboard", key="back_to_dashboard_history", on_click=go_to_dashboard)

elif st.session_state.active_page != "Dashboard":

    st.markdown(f"""
    <div class="hero">
        <div class="hero-kicker">SIGNALDESK AI WORKSPACE</div>
        <h1>{st.session_state.active_page}</h1>
        <p>This section is part of the SignalDesk AI platform. We will build and connect this module next.</p>
    </div>
    """, unsafe_allow_html=True)

    st.info(
        f"You selected {st.session_state.active_page}. "
        "This module is not built yet."
    )

    if st.button("← Back to Dashboard"):
        st.session_state.active_page = "Dashboard"
        st.rerun()

    st.stop()

# -----------------------------------------
# MAIN DASHBOARD
# -----------------------------------------

now = datetime.now().strftime("%A, %d %B %Y")

st.markdown(f"""
<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:15px;">
    <div>
        <div class="mini-label">YOUR FINANCIAL COMMAND CENTRE</div>
        <div style="font-size:13px;color:#8294b3;margin-top:5px;">{now}</div>
    </div>
    <div style="background:#13233b;border:1px solid #2c4265;padding:9px 14px;border-radius:30px;color:#8dbaff;font-size:12px;">
        ✦ EVIDENCE-DRIVEN RESEARCH
    </div>
</div>
""", unsafe_allow_html=True)

# HERO SECTION

st.markdown("""
<div class="hero">
    <div class="hero-orb"></div>
    <div class="hero-kicker">✦ THINK BEYOND THE MARKET</div>
    <h1>Research smarter.<br>Invest with evidence.</h1>
    <p>
        Explore companies, compare market perspectives, screen suspicious
        information and understand portfolio risk — all in one place.
    </p>
</div>
""", unsafe_allow_html=True)

# STOCK SEARCH

st.markdown('<div class="section-heading">⌕ What do you want to research?</div>',
            unsafe_allow_html=True)

with st.form("stock_search_form"):
    search_col, button_col = st.columns([4, 1])

    with search_col:
        stock_symbol = st.text_input(
            "Company or stock symbol",
            placeholder="Try RELIANCE.NS, TCS.NS, INFY.NS or AAPL..."
        )

    with button_col:
        st.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
        start_research = st.form_submit_button(
            "✦ Start Research",
            use_container_width=True
        )

    if start_research:
        cleaned_symbol = stock_symbol.strip().upper()

        if is_valid_ticker(cleaned_symbol):
            st.session_state.selected_stock = cleaned_symbol
            navigate_to_page("AI Research")
            st.rerun()
        else:
            st.warning("Please enter a company or stock symbol.")

if st.session_state.selected_stock:
    st.caption(
        f"Current research symbol: {st.session_state.selected_stock}"
    )

st.caption(
    "Indian stocks: add .NS for NSE symbols, for example RELIANCE.NS. "
    "Submitting a symbol opens the AI Research workspace."
)

# MARKET OVERVIEW

st.markdown('<div class="section-heading">◈ Market pulse</div>',
            unsafe_allow_html=True)

st.caption("Market quotes are retrieved from Yahoo Finance and may be delayed or unavailable.")

market_cols = st.columns(4)

market_items = [
    ("NIFTY 50", "^NSEI"),
    ("SENSEX", "^BSESN"),
    ("S&P 500", "^GSPC"),
    ("NASDAQ", "^IXIC")
]

for col, item in zip(market_cols, market_items):
    with col:
        show_market_card(item[0], item[1])

# MAIN CONTENT COLUMNS

st.markdown('<div class="section-heading">✧ Your research workspace</div>',
            unsafe_allow_html=True)

left_col, right_col = st.columns([1.55, 1])

with left_col:
    st.markdown("""
    <div class="panel">
        <div class="panel-title">📈 Market explorer</div>
        <div class="panel-subtitle">Explore recent NIFTY 50 price movement</div>
    </div>
    """, unsafe_allow_html=True)

    chart_data = get_chart_data("^NSEI")

    if not chart_data.empty:
        st.line_chart(
            chart_data,
            y="Close",
            use_container_width=True
        )
        st.caption("Source: Yahoo Finance • Approximate one-month historical view")
    else:
        st.warning("The market chart could not be loaded. Please try again later.")

    st.markdown("""
    <div class="panel">
        <div class="panel-title">🧠 How SignalDesk AI works</div>
        <div class="panel-subtitle">A research process designed to challenge assumptions</div>
        <br>
        <div style="color:#8bbaff;font-size:13px;font-weight:700;">01 — RESEARCH</div>
        <div style="color:#c0cde2;font-size:13px;">Collect market information, company news and evidence.</div>
        <br>
        <div style="color:#ad91ff;font-size:13px;font-weight:700;">02 — DEBATE</div>
        <div style="color:#c0cde2;font-size:13px;">Compare rule-based bullish, bearish and neutral signals.</div>
        <br>
        <div style="color:#49d6a5;font-size:13px;font-weight:700;">03 — VERIFY & FORECAST</div>
        <div style="color:#c0cde2;font-size:13px;">Check sources, assess risk and produce a reasoned forecast.</div>
    </div>
    """, unsafe_allow_html=True)

with right_col:
    st.markdown("""
    <div class="panel">
        <div class="panel-title">⭐ Your watchlist</div>
        <div class="panel-subtitle">Keep an eye on companies you follow</div>
    </div>
    """, unsafe_allow_html=True)

    new_watch = st.text_input(
        "Add a stock symbol",
        placeholder="Example: WIPRO.NS",
        key="new_watch_input"
    )

    if st.button("＋ Add to watchlist", use_container_width=True):
        new_watch = new_watch.strip().upper()

        if new_watch and not is_valid_ticker(new_watch):
            st.warning("Enter a valid Yahoo Finance-style ticker, such as WIPRO.NS or AAPL.")
        elif new_watch and new_watch not in st.session_state.watchlist:
            st.session_state.watchlist.append(new_watch)
            st.rerun()
        elif new_watch:
            st.warning("This stock is already in your watchlist.")

    if st.session_state.watchlist:
        for i, stock in enumerate(st.session_state.watchlist):
            price, change, percent = get_market_quote(stock)

            if price is None:
                price_text = "Price unavailable"
                change_text = "—"
                change_class = "neutral"
            else:
                price_text = f"₹{price:,.2f}"
                change_text = f"{percent:+.2f}%"
                change_class = "positive" if percent >= 0 else "negative"

            st.markdown(f"""
            <div class="stock-chip">
                <div style="display:flex;justify-content:space-between;">
                    <div>
                        <div class="stock-symbol">{stock}</div>
                        <div class="stock-note">{price_text}</div>
                    </div>
                    <div class="{change_class}" style="font-weight:700;">
                        {change_text}
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

            if st.button("Remove " + stock, key=f"remove_{i}"):
                st.session_state.watchlist.remove(stock)
                st.rerun()
    else:
        st.info("Your watchlist is empty. Add a stock symbol above.")

    st.markdown("""
    <div class="panel">
        <div class="panel-title">🛡️ Research principles</div>
        <div style="color:#b9c7dd;font-size:13px;line-height:1.8;">
            ✓ Evidence before opinions<br>
            ✓ Verify news before trusting it<br>
            ✓ Show uncertainty honestly<br>
            ✓ Paper trading only<br>
            ✓ Explain risks in simple language
        </div>
    </div>
    """, unsafe_allow_html=True)

# BOTTOM FEATURE CARDS

st.markdown('<div class="section-heading">⚡ Explore the intelligence tools</div>',
            unsafe_allow_html=True)

feature_cols = st.columns(3)

features = [
    ("🤖", "Multi-Agent Debate", "Let different AI perspectives challenge the same stock thesis.", "Agent Debate"),
    ("🔍", "News Integrity", "Identify suspicious claims, rumours and unverified headlines.", "News Verification"),
    ("📊", "Risk Intelligence", "Understand volatility, drawdowns and portfolio exposure.", "Risk Manager")
]

for col, feature in zip(feature_cols, features):
    with col:
        st.markdown(f"""
        <div class="panel" style="min-height:160px;">
            <div style="font-size:27px;">{feature[0]}</div>
            <div class="panel-title" style="margin-top:10px;">{feature[1]}</div>
            <div class="panel-subtitle" style="line-height:1.7;">{feature[2]}</div>
        </div>
        """, unsafe_allow_html=True)

        st.button(
            "Explore →",
            key=f"feature_{feature[3]}",
            use_container_width=True,
            on_click=navigate_to_page,
            args=(feature[3],)
        )

# FOOTER

st.markdown("""
<hr>
<div class="footer">
    <b>SIGNALDESK AI</b> &nbsp; | &nbsp; Intelligence over speculation.<br><br>
    For educational and research purposes only. Not investment advice.
    No real-money trading is supported.
</div>
""", unsafe_allow_html=True)

       
   


                
              
                           
