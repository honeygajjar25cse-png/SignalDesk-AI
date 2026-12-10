import feedparser
from urllib.parse import quote, urlparse
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime
from uuid import uuid4
from html import escape
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from ai_agents import run_multi_agent_debate, AgentProviderError, DEFAULT_MODEL
from storage import init_storage, load_state, save_state
from risk_engine import evaluate_buy_order, evaluate_sell_order
from input_validation import normalize_ticker_symbol
from forecast_metrics import calibration_summary, matured_training_indices

from intelligence_engine import (
    screen_claim,
    summarize_evidence,
    evidence_for_symbol,
    validate_source_url,
    score_forecast_outcome,
    build_evidence_brief,
    analyze_headline_clusters,
)

# ----------------------------------------
# PAGE CONFIGURATION
# -----------------------------------------

st.set_page_config(
    page_title="SignalDesk AI | Research Terminal",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# -----------------------------------------
# SESSION STATE + SQLITE WORKSPACE STORAGE
# -----------------------------------------

if "workspace_id" not in st.session_state:
    st.session_state.workspace_id = str(uuid4())

try:
    init_storage()
    _storage_available = True
except Exception as storage_error:
    _storage_available = False
    st.warning(f"Local workspace storage is unavailable: {storage_error}")

_persisted_defaults = {
    "watchlist": ["RELIANCE.NS", "TCS.NS", "INFY.NS"],
    "evidence_records": [],
    "claim_records": [],
    "forecast_history": [],
    "paper_cash": 1000000.0,
    "paper_positions": {},
    "paper_transactions": [],
    "risk_max_stock_exposure": 20,
    "risk_max_sector_exposure": 40,
    "ai_debate_results": {},
}
for _state_key, _default_value in _persisted_defaults.items():
    if _state_key not in st.session_state:
        if _storage_available:
            try:
                st.session_state[_state_key] = load_state(
                    st.session_state.workspace_id, _state_key, _default_value
                )
            except Exception:
                st.session_state[_state_key] = _default_value
        else:
            st.session_state[_state_key] = _default_value


def persist_workspace_state(state_key):
    """Save one state value without crashing the research workspace."""
    if not _storage_available:
        return False
    try:
        save_state(
            st.session_state.workspace_id,
            state_key,
            st.session_state[state_key],
        )
        return True
    except Exception as storage_error:
        st.warning(f"Could not save {state_key} to local SQLite storage: {storage_error}")
        return False


if "selected_stock" not in st.session_state:
    st.session_state.selected_stock = ""

if "active_page" not in st.session_state:
    st.session_state.active_page = "Dashboard"

if "page_navigation" not in st.session_state:
    st.session_state.page_navigation = st.session_state.active_page

# -----------------------------------------
# CUSTOM DESIGN
# -----------------------------------------

st.markdown("""
<style>
/* System font stack avoids a blocking third-party font request. */

html, body, [class*="css"] {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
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
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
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

.positive { color: #146c43; }
.negative { color: #a61b1b; }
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
    background: linear-gradient(100deg, #1f5ec4, #5c3ac5);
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
# ACCESSIBILITY: KEYBOARD, CONTRAST AND MOTION
# -----------------------------------------

st.markdown("""
<style>
/* A keyboard user can bypass repeated sidebar navigation and jump to page content. */
.skip-link {
    position: absolute;
    left: -10000px;
    top: 8px;
    z-index: 10000;
    padding: 10px 14px;
    border-radius: 8px;
    background: #17263d;
    color: #ffffff !important;
    font-weight: 700;
}
 .skip-link:focus {
    left: 12px;
    outline: 3px solid var(--a11y-focus) !important;
    outline-offset: 3px !important;
}

/* Keep keyboard focus clearly visible across native Streamlit controls. */
:where(button, a, input, textarea, select, [role="button"], [role="radio"],
       [role="tab"], [role="checkbox"], [role="combobox"], [tabindex]):focus-visible {
    outline: 3px solid #155eef !important;
    outline-offset: 3px !important;
    box-shadow: 0 0 0 4px rgba(21, 94, 239, .16) !important;
}

/* Use readable contrast for supporting copy and form guidance. */
.stApp [data-testid="stCaptionContainer"],
.stApp [data-testid="stHelp"],
.stApp small,
.stApp .stMarkdown small {
    color: #52647b !important;
}

/* Links remain visibly distinct and readable on the light workspace. */
.stApp a {
    color: #174ea6 !important;
    text-decoration: underline;
    text-underline-offset: 3px;
}

/* Give controls comfortable touch/click targets, including tabs and choices. */
.stButton > button,
.stFormSubmitButton > button,
.stDownloadButton > button,
.stTabs [data-baseweb="tab"],
.stRadio [role="radio"],
.stCheckbox [role="checkbox"] {
    min-height: 44px !important;
}
.stTextInput input,
.stTextArea textarea,
.stNumberInput input,
div[data-baseweb="select"] > div {
    min-height: 44px !important;
}

/* Honour the visitor's operating-system reduced-motion preference. */
@media (prefers-reduced-motion: reduce) {
    *,
    *::before,
    *::after {
        scroll-behavior: auto !important;
        animation-duration: .01ms !important;
        animation-iteration-count: 1 !important;
        transition-duration: .01ms !important;
    }
}

/* Keep the interface usable on narrow screens and at high zoom. */
@media (max-width: 640px) {
    .block-container {
        padding-left: 1rem !important;
        padding-right: 1rem !important;
    }
    .stButton > button,
    .stFormSubmitButton > button {
        width: 100%;
    }
}
</style>
""", unsafe_allow_html=True)

# -----------------------------------------
# MARKET DATA
# -----------------------------------------

@st.cache_data(ttl=300, show_spinner=False)
def get_history_data(symbol, period=None, start=None, end=None, auto_adjust=False):
    """Cache identical market-history requests to reduce repeated provider calls."""
    try:
        symbol = normalize_ticker_symbol(symbol)
        ticker = yf.Ticker(symbol)
        kwargs = {"auto_adjust": auto_adjust}
        if period:
            kwargs["period"] = period
        if start:
            kwargs["start"] = start
        if end:
            kwargs["end"] = end
        return ticker.history(**kwargs)
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=300)
def get_market_quote(symbol):
    try:
        data = get_history_data(symbol, period="5d")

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


@st.cache_data(ttl=300, show_spinner=False)
def get_market_quote_batch(symbols):
    """Fetch a deduplicated dashboard quote set with a bounded worker pool."""
    unique_symbols = tuple(dict.fromkeys(str(symbol) for symbol in symbols if str(symbol)))[:25]
    if not unique_symbols:
        return {}

    # A small fixed pool reduces serial dashboard wait without creating
    # unbounded requests to the market-data provider.
    worker_count = min(4, len(unique_symbols))
    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        quotes = list(executor.map(get_market_quote, unique_symbols))
    return dict(zip(unique_symbols, quotes))


@st.cache_data(ttl=300)
def get_chart_data(symbol):
    try:
        data = get_history_data(symbol, period="1mo")

        if data.empty:
            return pd.DataFrame()

        return data[["Close"]].dropna()

    except Exception:
        return pd.DataFrame()




@st.cache_data(ttl=300, show_spinner=False)
def get_news_entries(query, limit=10):
    """Fetch and cache a small, normalized Google News RSS result set."""
    news_url = (
        "https://news.google.com/rss/search?q="
        + quote(str(query), safe="")
        + "&hl=en-IN&gl=IN&ceid=IN:en"
    )
    try:
        # Bound network wait so an unavailable RSS provider cannot stall a page.
        with urllib.request.urlopen(news_url, timeout=8) as response:
            # Bound downloaded bytes as well as parsed entry count to limit
            # memory use if an upstream feed unexpectedly becomes very large.
            parsed = feedparser.parse(response.read(1_000_000))
        rows = []
        for entry in parsed.entries[:max(1, min(int(limit), 30))]:
            source = entry.get("source") or {}
            rows.append({
                "title": str(entry.get("title", "Untitled article")),
                "link": str(entry.get("link", "")),
                "published": str(entry.get("published", "Date unavailable")),
                "source": {"title": str(source.get("title", "News source"))},
            })
        return rows
    except Exception:
        return []


def _valid_optional_symbol(value):
    try:
        normalize_ticker_symbol(value)
        return True
    except ValueError:
        return False


def format_price(value):
    if value is None:
        return "Unavailable"
    return f"₹{value:,.2f}"


def show_market_card(title, symbol, quote):
    price, change, percent = quote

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
        <div class="brand"><span class="sidebar-brand-mark">S</span>SIGNAL<span>DESK</span></div>
        <div class="brand-sub">INTELLIGENCE TERMINAL</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### WORKSPACE")

    pages = [
        "Dashboard",
        "AI Research",
        "Agent Debate",
        "Forecast Centre",
        "Forecast History",
        "Intelligence Trace",
        "News Verification",
        "Evidence Centre",
        "Paper Portfolio",
        "Risk Manager"
    ]

    selected_page = st.radio(
        "Workspace navigation",
        pages,
        index=pages.index(st.session_state.page_navigation),
        key="page_navigation",
        help="Choose a workspace section. You can navigate this list with your keyboard."
    )

    st.session_state.active_page = selected_page

    st.divider()

    st.markdown("### YOUR WATCHLIST")

    for stock in st.session_state.watchlist:
        st.markdown(
            f"<div class='stock-chip'>"
            f"<div class='stock-symbol'>◈ {escape(stock)}</div>"
            f"<div class='stock-note'>Click research to analyse</div>"
            f"</div>",
            unsafe_allow_html=True
        )

    st.divider()

    st.markdown("""
    <div style="background:#f7faff;padding:14px;border-radius:14px;border:1px solid #e0e9f4;">
        <div style="color:#174ea6;font-size:10px;font-weight:800;letter-spacing:2px;">
            WORKSPACE STATUS
        </div>
        <div style="color:#167a59;font-size:13px;font-weight:700;margin-top:9px;">
            ● Research workspace ready
        </div>
        <div style="color:#52647b;font-size:11px;line-height:1.55;margin-top:6px;">
            External quotes and headlines depend on third-party availability.
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.caption("SignalDesk AI • Educational research only")


# Provide a keyboard-accessible way to bypass the repeated sidebar navigation.
st.markdown(
    '<a class="skip-link" href="#main-content">Skip to main content</a>'
    '<div id="main-content" tabindex="-1"></div>',
    unsafe_allow_html=True,
)


# -----------------------------------------
# PAGE-SPECIFIC VISUAL THEMES
# -----------------------------------------

page_themes = {
    "Dashboard": {
        "accent": "#63b8ff",
        "glow": "rgba(64, 145, 255, .22)",
        "deep": "#101e36",
        "secondary": "#192d4b"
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
    "Intelligence Trace": {
        "accent": "#4f9ee8",
        "glow": "rgba(79, 158, 232, .18)",
        "deep": "#152b42",
        "secondary": "#1e4566"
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
    color: #52647b !important;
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
    color: #52647b !important;
}
.metric-value,
.panel-title,
.stock-symbol {
    color: #1d2d43 !important;
}
.metric-change.neutral,
.neutral {
    color: #52647b !important;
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
    color: #52647b !important;
}

/* WCAG-oriented contrast for secondary labels on the light workspace. */
.brand-sub,
.mini-label,
.metric-name,
.panel-subtitle,
.stock-note,
.signal-stat span,
.workflow-card p,
.stApp [data-testid="stCaptionContainer"],
.stApp [data-testid="stHelp"],
.stApp small {
    color: #52647b !important;
}
.metric-change.neutral,
.neutral {
    color: #52647b !important;
}
.stApp a {
    color: #174ea6 !important;
    text-decoration: underline !important;
    text-underline-offset: 3px;
}
/* Ensure compact labels on white dashboard cards also meet text contrast. */
.signal-kicker,
.workflow-card .step {
    color: #174ea6 !important;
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
# PRODUCT POLISH: RESPONSIVE, EVIDENCE-FIRST VISUAL SYSTEM
# -----------------------------------------

st.markdown("""
<style>
.block-container { max-width: 1480px; padding-left: clamp(1rem, 3vw, 2.8rem); padding-right: clamp(1rem, 3vw, 2.8rem); }
.hero { border-radius: 26px !important; padding: clamp(25px, 4vw, 48px) !important; position: relative; }
.hero h1 { font-size: clamp(2.2rem, 5vw, 4rem) !important; letter-spacing: -0.055em; max-width: 780px; }
.hero p { max-width: 690px; font-size: 1rem !important; }
.section-heading { margin-top: 2rem !important; margin-bottom: .9rem !important; font-size: 1.2rem !important; letter-spacing: -.02em; }
.metric-card, .panel, .stock-chip {
    border-radius: 18px !important;
    box-shadow: 0 8px 26px rgba(26, 48, 78, .055) !important;
}
.panel { padding: 20px !important; }
.panel [style*="color:white"], .panel [style*="color: white"] { color: #1d2d43 !important; }
.panel [style*="color:#c0cde2"], .panel [style*="color:#b9c7dd"], .panel [style*="color:#91a2bf"], .panel [style*="color:#b4c2dc"] { color: #52647b !important; }
.metric-card { min-height: 118px; padding: 18px !important; }
.metric-value { letter-spacing: -.04em; }
.stButton > button, .stFormSubmitButton > button {
    border-radius: 12px !important; min-height: 44px; font-weight: 700 !important;
    transition: transform .18s ease, box-shadow .18s ease !important;
}
.stButton > button:hover, .stFormSubmitButton > button:hover {
    transform: translateY(-1px); box-shadow: 0 9px 22px rgba(30, 55, 90, .13) !important;
}
.stTextInput input, .stTextArea textarea, .stNumberInput input {
    border-radius: 12px !important; min-height: 44px;
}
div[data-testid="stExpander"] { border: 1px solid #e2e9f2; border-radius: 14px; background: #fff; }
div[data-testid="stDataFrame"] { border: 1px solid #e2e9f2; border-radius: 14px; overflow: hidden; }
.signal-kicker { color: #174ea6; font-size: 11px; font-weight: 800; letter-spacing: .17em; text-transform: uppercase; }
.signal-pill { display: inline-block; padding: 7px 11px; border: 1px solid #dce7f5; border-radius: 999px; background: rgba(255,255,255,.78); color: #385574; font-size: 11px; font-weight: 700; letter-spacing: .04em; }
.signal-stat { background: #fff; border: 1px solid #e3eaf3; border-radius: 16px; padding: 16px 17px; min-height: 100px; box-shadow: 0 8px 22px rgba(36,58,86,.04); }
.signal-stat strong { display:block; color:#1d2d43; font-size:19px; letter-spacing:-.03em; margin:7px 0 3px; }
.signal-stat span { color:#52647b; font-size:11px; line-height:1.5; }
.workflow-card { background:#fff; border:1px solid #e2e9f2; border-radius:16px; padding:17px; min-height:150px; box-shadow:0 7px 20px rgba(36,58,86,.04); }
.workflow-card .step { color:#174ea6; font-size:10px; font-weight:800; letter-spacing:.15em; }
.workflow-card h4 { color:#1d2d43; font-size:15px; margin:9px 0 6px; }
.workflow-card p { color:#52647b; font-size:12px; line-height:1.6; margin:0; }
.sidebar-brand-mark { width:34px; height:34px; display:inline-flex; align-items:center; justify-content:center; border-radius:11px; background:#174ea6; color:#ffffff !important; font-weight:900; margin-right:9px; }
.footer { line-height:1.8; }
@media (max-width: 760px) {
  .hero { padding: 24px !important; }
  .hero-orb { width: 100px; height: 100px; right: 3%; opacity: .55; }
  .section-heading { font-size: 1.05rem !important; }
}
</style>
""", unsafe_allow_html=True)


# -----------------------------------------
# ACCESSIBILITY: CONSISTENT DARK AND LIGHT SURFACE CONTRAST

st.markdown("""
<style>
:root {
    --a11y-text-primary: #243247;
    --a11y-text-secondary: #52647b;
    --a11y-link: #174ea6;
    --a11y-success: #146c43;
    --a11y-warning: #8a4b08;
    --a11y-danger: #a61b1b;
    --a11y-info: #164e80;
    --a11y-dark-primary: #edf2ff;
    --a11y-dark-secondary: #b4c2dc;
    --a11y-dark-link: #9ec5ff;
    --a11y-dark-success: #75d6a4;
    --a11y-dark-warning: #ffd07a;
    --a11y-dark-danger: #ff9ba7;
    --a11y-focus: #3b82f6;
    --a11y-surface: #ffffff;
    --a11y-surface-muted: #f4f7fb;
}

/* The page and sidebar are dark; keep their default copy light and readable. */
.stApp,
.stApp [data-testid="stMain"],
.stApp .block-container,
section[data-testid="stSidebar"] {
    color: var(--a11y-dark-primary);
}
.stApp [data-testid="stCaptionContainer"],
.stApp [data-testid="stHelp"],
.stApp small,
.stApp .stMarkdown small,
.stApp .metric-name,
.stApp .panel-subtitle,
.stApp .stock-note,
.stApp .footer,
.stApp .stTabs [data-baseweb="tab"],
.stApp [data-testid="stExpander"] summary,
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
section[data-testid="stSidebar"] [data-testid="stHelp"] {
    color: var(--a11y-dark-secondary) !important;
}
section[data-testid="stSidebar"] * {
    color: #dce6fa;
}
section[data-testid="stSidebar"] a {
    color: var(--a11y-dark-link) !important;
}
.stApp a {
    color: var(--a11y-dark-link) !important;
    text-decoration: underline;
    text-underline-offset: 3px;
}

/* Streamlit-native markdown, headings and metric widgets inherit the dark
   workspace palette; explicit white cards and alerts are scoped below. */
.stApp [data-testid="stMarkdownContainer"] p,
.stApp [data-testid="stMarkdownContainer"] li,
.stApp [data-testid="stMarkdownContainer"] blockquote,
.stApp h1,
.stApp h2,
.stApp h3,
.stApp h4 {
    color: var(--a11y-dark-primary);
}
.stApp .hero p {
    color: var(--a11y-dark-secondary);
}
.stApp [data-testid="stMetricLabel"] p {
    color: var(--a11y-dark-secondary) !important;
}
.stApp [data-testid="stMetricValue"] {
    color: var(--a11y-dark-primary) !important;
}
.stApp .hero-kicker {
    color: #83b7ff !important;
}
.stApp .signal-kicker,
.stApp .workflow-card .step {
    color: var(--a11y-link) !important;
    text-decoration: none !important;
}

/* Dark cards use light copy; the white workflow/stat cards use dark copy. */
.stApp .hero,
.stApp .panel,
.stApp .metric-card,
.stApp .stock-chip {
    color: var(--a11y-dark-primary);
}
.stApp .metric-value,
.stApp .panel-title,
.stApp .stock-symbol {
    color: var(--a11y-dark-primary);
}
.stApp .positive { color: var(--a11y-dark-success) !important; }
.stApp .negative { color: var(--a11y-dark-danger) !important; }
.stApp .neutral { color: var(--a11y-dark-secondary) !important; }

.stApp .signal-stat,
.stApp .workflow-card,
.stApp [data-testid="stDataFrame"],
.stApp [data-testid="stTable"] {
    color: var(--a11y-text-primary);
}
.stApp .signal-stat span,
.stApp .workflow-card p {
    color: var(--a11y-text-secondary) !important;
}
.stApp .signal-stat strong,
.stApp .workflow-card h4 {
    color: var(--a11y-text-primary) !important;
}
.stApp .workflow-card a,
.stApp .signal-stat a {
    color: var(--a11y-link) !important;
}

/* Form labels and input values remain legible against the dark input surfaces. */
.stApp .stRadio label,
.stApp .stCheckbox label,
.stApp .stMultiSelect label,
.stApp .stSelectbox label,
.stApp .stTextInput label,
.stApp .stNumberInput label,
.stApp .stTextArea label,
.stApp .stSlider label,
.stApp .stDateInput label,
.stApp .stTimeInput label {
    color: var(--a11y-dark-primary) !important;
}
.stApp input,
.stApp textarea,
.stApp [role="combobox"],
.stApp [data-baseweb="select"] * {
    color: var(--a11y-dark-primary) !important;
}
.stApp input::placeholder,
.stApp textarea::placeholder {
    color: var(--a11y-dark-secondary) !important;
    opacity: 1;
}
.stApp .stTabs [aria-selected="true"] {
    color: var(--a11y-dark-link) !important;
    border-bottom-color: var(--a11y-dark-link) !important;
}

/* Status alerts are deliberately white surfaces with dark semantic text. */
.stApp div[data-testid="stAlert"] {
    background: var(--a11y-surface) !important;
    color: var(--a11y-text-primary) !important;
    border: 1px solid #cbd5e1 !important;
}
.stApp div[data-testid="stAlert"] p,
.stApp div[data-testid="stAlert"] span,
.stApp div[data-testid="stAlert"] li {
    color: var(--a11y-text-primary) !important;
}
.stApp div[data-testid="stAlert"] a {
    color: var(--a11y-link) !important;
}

/* Charts and tabular outputs use light surfaces and dark labels. */
.stApp [data-testid="stVegaLiteChart"],
.stApp [data-testid="stArrowVegaLiteChart"],
.stApp [data-testid="stLineChart"],
.stApp [data-testid="stBarChart"] {
    background: var(--a11y-surface) !important;
    color: var(--a11y-text-primary) !important;
}
.stApp [data-testid="stVegaLiteChart"] svg text,
.stApp [data-testid="stArrowVegaLiteChart"] svg text,
.stApp [data-testid="stLineChart"] svg text,
.stApp [data-testid="stBarChart"] svg text {
    fill: var(--a11y-text-secondary) !important;
}

/* The focus ring has at least 3:1 contrast on both dark and light surfaces. */
:where(button, a, input, textarea, select, [role="button"], [role="radio"],
       [role="tab"], [role="checkbox"], [role="combobox"], [tabindex]):focus-visible {
    outline: 3px solid var(--a11y-focus) !important;
    outline-offset: 3px !important;
    box-shadow: 0 0 0 4px rgba(59, 130, 246, .20) !important;
}

/* Do not fade disabled controls so far that their labels disappear. */
.stApp [aria-disabled="true"],
.stApp button:disabled {
    opacity: .72 !important;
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


@st.cache_data(ttl=3600, show_spinner=False)
def run_walk_forward_forecast(close, horizon_days):
    """
    Cache deterministic walk-forward calculations for the same price history
    and horizon so ordinary Streamlit reruns do not repeat model fitting.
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
    # Build a positional lookup once instead of scanning the full index for
    # every walk-forward prediction (avoids repeated O(n) searches).
    position_to_row = {
        int(position): row_index
        for row_index, position in enumerate(original_positions)
    }
    test_probabilities = []
    test_baseline_probabilities = []
    test_outcomes = []

    for position in range(test_start, len(close) - horizon_days):
        # Only train on examples whose forward outcome ended before this date.
        train_indices = matured_training_indices(
            original_positions, position, horizon_days, max_samples=400
        )
        if len(train_indices) < 80:
            continue

        model = fit_direction_model(
            x_all[train_indices],
            y_all[train_indices]
        )
        row = position_to_row.get(position)
        if row is None:
            continue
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
    matured_indices = matured_training_indices(
        original_positions, len(close), horizon_days, max_samples=400
    )
    if len(matured_indices) < 80:
        raise ValueError("Not enough matured historical examples for today's forecast.")

    final_model = fit_direction_model(
        x_all[matured_indices],
        y_all[matured_indices]
    )
    latest_features = features.iloc[-1].to_numpy(dtype=float)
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

if st.session_state.active_page == "AI Research":

    st.markdown("""
    <div class="hero">
        <div class="hero-kicker">SIGNALDESK AI / INTELLIGENCE LAB</div>
        <h1>Research Room.</h1>
        <p>Explore price history, technical indicators, market headlines and
        evidence linked to your selected company.</p>
    </div>
    """, unsafe_allow_html=True)

    st.caption("This workspace uses market-price data, technical indicators and news headlines. It is not a full fundamental valuation and does not independently verify news.")
    st.markdown('<h2 class="section-heading">⌕ Select a company to investigate</h2>',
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
        if research_symbol.strip():
            try:
                st.session_state.selected_stock = normalize_ticker_symbol(research_symbol)
            except ValueError as error:
                st.error(str(error))
            else:
                st.rerun()
        else:
            st.warning("Enter a valid stock symbol.")

    symbol = st.session_state.selected_stock or "RELIANCE.NS"

    st.markdown(f"""
    <div class="panel">
        <div class="mini-label">CURRENT RESEARCH TARGET</div>
        <div style="font-family:'Space Grotesk';font-size:27px;
                    font-weight:700;color:white;margin-top:8px;">
            {escape(symbol)}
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
            technical_color = "#146c43"
        elif latest < sma20 and (sma50 is None or latest < sma50):
            technical_view = "Negative technical trend"
            technical_color = "#a61b1b"
        else:
            technical_view = "Mixed technical trend"
            technical_color = "#8a4b08"

        st.markdown('<h2 class="section-heading">◈ Company market snapshot</h2>',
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

        # Show the same evidence ledger in Research and Debate so the workflow shares one source of context.
        research_brief = build_evidence_brief(
            st.session_state.get("evidence_records", []), symbol
        )
        st.markdown('<h2 class="section-heading">📚 Evidence linked to this research</h2>', unsafe_allow_html=True)
        st.info(
            f"{research_brief['summary']['balance']} · "
            f"{research_brief['summary']['total']} record(s) · "
            f"{research_brief['summary']['reviewed']} assessed"
        )
        st.caption(research_brief["next_step"])
        if research_brief["sources"]:
            for evidence_item in research_brief["sources"][:3]:
                with st.expander(f"{evidence_item['status']} · {evidence_item['source_title']}"):
                    st.write(evidence_item["claim"])
                    st.write(evidence_item["passage"])
                    if evidence_item["source_url"]:
                        source_ok, _ = validate_source_url(evidence_item["source_url"])
                        if source_ok:
                            st.link_button("Open submitted source", evidence_item["source_url"])
                    st.caption("User-submitted evidence. Source contents have not been independently authenticated.")
        else:
            st.caption("No matching evidence yet. Submit a source and passage in Intelligence Trace to connect it to this research.")

        # PRICE CHART
        st.markdown('<h2 class="section-heading">📈 Price performance</h2>',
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

        chart = get_history_data(symbol, period=period_map[period])

        if not chart.empty:
            st.caption("Chart description: historical daily closing prices for the selected company. Read the latest price and technical indicators above for the current context.")
            st.line_chart(chart[["Close"]], use_container_width=True)
        else:
            st.warning("Chart data is temporarily unavailable.")

        # TECHNICAL ANALYSIS
        st.markdown('<h2 class="section-heading">🧠 Technical intelligence</h2>',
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
        st.markdown('<h2 class="section-heading">📰 Company news intelligence</h2>',
                    unsafe_allow_html=True)

        with st.spinner("Searching recent news..."):
            news_entries = get_news_entries(symbol + " stock company", limit=8)

        if news_entries:
            for article in news_entries:
                headline = article.get("title", "Untitled article")
                article_link = article.get("link", "")
                published = article.get("published", "Date unavailable")
                source = article.get("source", {}).get("title", "News source")
                safe_headline = escape(headline)
                safe_source = escape(source)
                safe_published = escape(published)
                article_url_ok, _ = validate_source_url(article_link)
                safe_article_link = escape(article_link if article_url_ok else "#", quote=True)

                st.markdown(f"""
                <div class="panel">
                    <div class="mini-label">{safe_source}</div>
                    <div class="panel-title" style="margin-top:8px;">
                        {safe_headline}
                    </div>
                    <div class="panel-subtitle" style="margin-top:8px;">
                        {safe_published}
                    </div>
                    <a href="{safe_article_link}" target="_blank"
                       style="color:#83b7ff;font-size:13px;">
                       Read original article ↗
                    </a>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("No news articles were returned. Try again later.")

        # Evidence context is displayed alongside research; it does not change technical indicators.
        research_evidence = evidence_for_symbol(st.session_state.get("evidence_records", []), symbol)
        if research_evidence:
            st.markdown('<h2 class="section-heading">📚 Linked evidence context</h2>', unsafe_allow_html=True)
            research_evidence_summary = summarize_evidence(research_evidence)
            st.metric("Evidence records available", research_evidence_summary["total"])
            st.warning(f"{research_evidence_summary['balance']}. Assessments are user-entered and require human review; this context does not alter the technical signals.")
            for evidence_item in research_evidence[:5]:
                with st.expander(evidence_item.get("source_title", "Evidence source")):
                    st.write(evidence_item.get("claim", ""))
                    st.write(evidence_item.get("passage", ""))
                    if evidence_item.get("source_url") and validate_source_url(evidence_item["source_url"])[0]:
                        st.link_button("Open submitted source", evidence_item["source_url"])

        # RESEARCH SUMMARY
        st.markdown('<h2 class="section-heading">✦ Research desk summary</h2>',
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
        <h1>Four perspectives.<br>One transparent review.</h1>
        <p>Compare rule-based bullish, bearish and neutral technical signals,
        then inspect a judge summary with the supporting evidence in view.</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown(
        '<h2 class="section-heading">⚔️ Configure your debate</h2>',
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
        if debate_symbol.strip():
            try:
                st.session_state.selected_stock = normalize_ticker_symbol(debate_symbol)
            except ValueError as error:
                st.error(str(error))
            else:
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

        with st.spinner("Calculating technical signals and assembling the debate..."):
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

            # JUDGE AGENT
            if bull_score > bear_score:
                verdict = "BULLISH"
                verdict_color = "#146c43"
                verdict_reason = "More of the selected technical indicators support a positive trend."
            elif bear_score > bull_score:
                verdict = "BEARISH"
                verdict_color = "#a61b1b"
                verdict_reason = "More of the selected technical indicators support a negative trend."
            else:
                verdict = "NEUTRAL"
                verdict_color = "#8a4b08"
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
                '<h2 class="section-heading">⚖️ Meet the analysis perspectives</h2>',
                unsafe_allow_html=True
            )

            agent_cols = st.columns(4)

            agents = [
                ("🐂", "BULL PERSPECTIVE", "Highlights positive technical signals", "#146c43"),
                ("🐻", "BEAR PERSPECTIVE", "Challenges the positive thesis", "#a61b1b"),
                ("⚖️", "NEUTRAL REVIEW", "Surfaces context and limitations", "#8a4b08"),
                ("👑", "RULE-BASED JUDGE", "Summarises the competing signals", "#9c8bff")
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
                        <div style="color:#146c43;font-size:11px;margin-top:12px;">
                            ● RULE-BASED ANALYSIS
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

            st.markdown(
                '<h2 class="section-heading">💬 The debate</h2>',
                unsafe_allow_html=True
            )

            tab1, tab2, tab3 = st.tabs([
                "🐂 Bull case",
                "🐻 Bear case",
                "⚖️ Neutral review"
            ])

            with tab1:
                st.markdown("""
                <div class="panel">
                    <div class="panel-title" style="color:#146c43;">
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
                    <div class="panel-title" style="color:#a61b1b;">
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
                    <div class="panel-title" style="color:#8a4b08;">
                        The Neutral Agent's perspective
                    </div>
                    <div class="panel-subtitle">
                        Facts, limitations and uncertainties
                    </div>
                """, unsafe_allow_html=True)

                for point in neutral_points:
                    st.markdown(f"⚪ {point}")

                st.markdown("</div>", unsafe_allow_html=True)

            # Evidence brief: trace human-entered records without treating them as verified facts.
            evidence_brief = build_evidence_brief(
                st.session_state.get("evidence_records", []), symbol
            )
            debate_evidence = evidence_brief["sources"]
            st.markdown('<h2 class="section-heading">📚 Evidence brief for the Judge</h2>', unsafe_allow_html=True)
            st.info(
                f"{evidence_brief['summary']['balance']} · "
                f"{evidence_brief['summary']['total']} matching record(s) · "
                f"{evidence_brief['summary']['reviewed']} assessed"
            )
            st.write(evidence_brief["next_step"])
            if debate_evidence:
                for evidence_item in debate_evidence[:5]:
                    with st.expander(f"{evidence_item['status']} · {evidence_item['source_title']}"):
                        st.write(evidence_item["claim"])
                        st.write(evidence_item["passage"])
                        if evidence_item["source_url"]:
                            url_ok, _ = validate_source_url(evidence_item["source_url"])
                            if url_ok:
                                st.link_button("Open submitted source", evidence_item["source_url"])
                        st.caption("Assessment is user-entered; inspect the original source before relying on it.")
            else:
                st.caption("No evidence records are currently linked to this ticker. Add a claim in Intelligence Trace.")
            st.caption(evidence_brief["forecast_policy"])


            # Evidence is a review constraint, not an automatic override of technical indicators.
            if evidence_brief["summary"]["balance"] == "MIXED EVIDENCE":
                verdict_reason += " Matching submitted evidence has conflicting assessments, so the thesis remains contested."
            elif evidence_brief["summary"]["reviewed"] == 0 and evidence_brief["summary"]["total"] > 0:
                verdict_reason += " Matching evidence passages are not yet assessed; no evidential confirmation is claimed."

            # JUDGE VERDICT
            st.markdown(
                '<h2 class="section-heading">👑 Judge Agent — Final verdict</h2>',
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

            st.warning(
                "The Bull/Bear/Neutral/Judge panel above is a deterministic technical baseline. "
                "Its agreement indicator is not a probability or calibrated confidence."
            )

            st.markdown('<h2 class="section-heading">✦ Advanced AI research panel</h2>', unsafe_allow_html=True)
            st.caption(
                "Optional: runs separate Bull, Bear, Skeptic and Judge prompts through one Gemini model. "
                "These are role-separated model calls, not four independent models."
            )
            try:
                gemini_api_key = st.secrets.get("GEMINI_API_KEY", "")
                gemini_model = st.secrets.get("GEMINI_MODEL", DEFAULT_MODEL)
            except Exception:
                gemini_api_key = os.getenv("GEMINI_API_KEY", "")
                gemini_model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL)

            if not gemini_api_key:
                st.info(
                    "AI provider key is not configured. The rule-based debate remains available. "
                    "To enable the AI panel, add GEMINI_API_KEY to Streamlit Community Cloud → App settings → Secrets."
                )
                with st.expander("Show the required Streamlit Secrets format"):
                    st.code(
                        'GEMINI_API_KEY = "paste-your-own-key-here"\n'
                        'GEMINI_MODEL = "gemini-2.5-flash"',
                        language="toml"
                    )
            else:
                if st.button("Run 4-role AI review", type="primary", use_container_width=True, key=f"run_ai_debate_{symbol}"):
                    market_context = {
                        "latest_close": round(latest, 4),
                        "sma20": round(sma20, 4),
                        "sma50": round(sma50, 4) if sma50 is not None else None,
                        "momentum_21d_pct": round(momentum, 3),
                        "annualized_historical_volatility_pct": round(volatility, 3),
                        "rule_based_bull_score": bull_score,
                        "rule_based_bear_score": bear_score,
                    }
                    with st.spinner("Bull, Bear, Skeptic and Judge are reviewing the supplied data..."):
                        try:
                            ai_result = run_multi_agent_debate(
                                gemini_api_key,
                                symbol,
                                market_context,
                                debate_evidence,
                                model=gemini_model,
                            )
                            st.session_state.ai_debate_results[symbol] = {
                                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                                "result": ai_result,
                            }
                            persist_workspace_state("ai_debate_results")
                            st.success("AI review completed. Review the role outputs and source trace below.")
                        except AgentProviderError as agent_error:
                            st.error(f"AI review could not be completed: {agent_error}")
                        except Exception as agent_error:
                            st.error(f"Unexpected AI review error: {agent_error}")

            saved_ai_review = st.session_state.get("ai_debate_results", {}).get(symbol)
            if saved_ai_review:
                ai_result = saved_ai_review["result"]
                st.caption(
                    f"Latest AI review: {saved_ai_review['created_at']} · "
                    f"{ai_result.get('provider')} · {ai_result.get('model')}"
                )
                for role_name, role_result in ai_result.get("roles", {}).items():
                    with st.expander(f"{role_name} role · {role_result.get('stance', 'UNRESOLVED')}"):
                        st.write(role_result.get("summary", "No summary returned."))
                        for point in role_result.get("key_points", []):
                            st.markdown(f"- {point}")
                        if role_result.get("uncertainties"):
                            st.markdown("**Uncertainties**")
                            for uncertainty in role_result["uncertainties"]:
                                st.markdown(f"- {uncertainty}")
                judge_result = ai_result.get("judge", {})
                st.markdown("#### 👑 AI Judge synthesis")
                st.info(f"**{judge_result.get('stance', 'UNRESOLVED')}** — {judge_result.get('summary', '')}")
                if judge_result.get("probability_up") is not None:
                    st.metric(
                        "AI-assessed probability of an upward move",
                        f"{judge_result['probability_up'] * 100:.1f}%",
                        help="Subjective model assessment, not a calibrated forecast or investment recommendation."
                    )
                for point in judge_result.get("key_points", []):
                    st.markdown(f"- {point}")
                if judge_result.get("uncertainties"):
                    st.markdown("**What remains uncertain**")
                    for uncertainty in judge_result["uncertainties"]:
                        st.markdown(f"- {uncertainty}")
                cited_ids = judge_result.get("cited_record_ids", [])
                if cited_ids:
                    evidence_by_id = {
                        str(item.get("record_id")): item
                        for item in st.session_state.get("evidence_records", [])
                    }
                    st.markdown("**Submitted evidence cited by the AI Judge**")
                    for record_id in cited_ids:
                        cited = evidence_by_id.get(record_id)
                        if cited:
                            st.write(
                                f"{cited.get('source_title', 'Source')} · "
                                f"{cited.get('status', 'Not reviewed')}"
                            )
                            cited_url = cited.get("source_url", "")
                            if cited_url and validate_source_url(cited_url)[0]:
                                st.link_button("Open cited source", cited_url)
                st.caption(ai_result.get("note", "AI-generated analysis requires human review."))

            st.markdown("""
            <div class="panel">
                <div class="panel-title">📌 Judge's limitations</div>
                <div class="panel-subtitle" style="line-height:1.9;">
                    • The technical baseline uses historical price indicators only.<br>
                    • AI role outputs depend on the configured model and supplied context.<br>
                    • Submitted sources are not independently fetched or authenticated.<br>
                    • Model-generated probability is not calibrated unless separately tested.<br>
                    • No output is a guarantee of future performance or a personal investment recommendation.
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
        if forecast_symbol.strip():
            try:
                st.session_state.selected_stock = normalize_ticker_symbol(forecast_symbol)
            except ValueError as error:
                st.error(str(error))
            else:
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
                history = get_history_data(symbol, period="5y", auto_adjust=True)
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
            calibration = calibration_summary(results["probabilities"], results["outcomes"])
            if probability_up >= 0.55:
                direction, direction_color = "BULLISH", "#146c43"
            elif probability_up <= 0.45:
                direction, direction_color = "BEARISH", "#a61b1b"
            else:
                direction, direction_color = "UNCERTAIN", "#8a4b08"

            st.markdown('<h2 class="section-heading">🔮 Current forecast</h2>', unsafe_allow_html=True)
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

            st.markdown('<h2 class="section-heading">🧪 Historical validation</h2>', unsafe_allow_html=True)
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Test predictions", results["test_count"])
            m2.metric("Directional accuracy", f'{results["accuracy"] * 100:.1f}%')
            m3.metric("Baseline Brier", f'{results["baseline_brier"]:.3f}')
            brier_delta = results["brier_score"] - results["baseline_brier"]
            m4.metric("Brier vs baseline", f'{brier_delta:+.3f}', delta=f'{"Better" if brier_delta < 0 else "Worse"} than baseline', delta_color="inverse")
            m5.metric("Calibration error (ECE)", f'{calibration["expected_calibration_error"]:.3f}', help="Lower is better; sample-based reliability gap, not proof of future calibration.")

            st.caption(
                "Calibration diagnostic: forecasts are grouped into probability bands and compared with the observed up-move rate. "
                + calibration["interpretation"]
            )
            calibration_table = pd.DataFrame(calibration["bins"])
            if not calibration_table.empty:
                st.caption("Calibration table: each row compares average predicted probability with observed up-move frequency in that band.")
                st.table(calibration_table.round({"Mean predicted": 3, "Observed up rate": 3, "Absolute gap": 3}))

            st.caption(
                f"Historical positive-outcome rate in the test sample: "
                f'{results["base_rate"] * 100:.1f}%. Test predictions: '
                f'{results["test_count"]}. The baseline predicts this same '
                "historical base rate for every test case."
            )

            st.markdown('<h2 class="section-heading">📈 Recent price history</h2>', unsafe_allow_html=True)
            st.caption("Chart description: the company's recent adjusted closing prices over the historical window used for the forecast.")
            st.line_chart(close.tail(180), use_container_width=True)

            st.markdown('<h2 class="section-heading">🧠 How to interpret this result</h2>', unsafe_allow_html=True)
            forecast_key = f"{symbol}|{horizon}|{str(close.index[-1])}"
            if not any(item.get("run_key") == forecast_key for item in st.session_state.forecast_history):
                st.session_state.forecast_history.append({
                    "run_key": forecast_key,
                    "symbol": symbol,
                    "horizon": horizon,
                    "run_time": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "price_date": str(close.index[-1]),
                    "latest_close": latest,
                    "probability_up": probability_up,
                    "direction": direction,
                    "brier_score": results["brier_score"],
                    "baseline_brier": results["baseline_brier"],
                    "calibration_error": calibration["expected_calibration_error"],
                    "accuracy": results["accuracy"],
                    "test_count": results["test_count"],
                })

            persist_workspace_state("forecast_history")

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

elif st.session_state.active_page == "Forecast History":

    st.markdown("""
    <div class="hero">
        <div class="hero-kicker">SIGNALDESK AI / MODEL AUDIT</div>
        <h1>Forecast history.<br>Accountability over hindsight.</h1>
        <p>Track forecasts, check matured outcomes and measure realized probability error instead of relying only on backtests.</p>
    </div>
    """, unsafe_allow_html=True)

    history_rows = st.session_state.get("forecast_history", [])
    if history_rows:
        if st.button("Check matured forecast outcomes", type="primary", use_container_width=True):
            horizon_sessions = {"1 Week": 5, "4 Weeks": 20, "3 Months": 60}
            checked, pending, failed = 0, 0, 0
            with st.spinner("Checking future adjusted prices for saved forecasts..."):
                for item in st.session_state.forecast_history:
                    try:
                        sessions = horizon_sessions.get(item.get("horizon"))
                        if not sessions:
                            item["outcome_status"] = "Unsupported horizon"
                            continue
                        forecast_date = pd.Timestamp(item["price_date"]).date()
                        start_date = forecast_date + pd.Timedelta(days=1)
                        end_date = forecast_date + pd.Timedelta(days=max(180, sessions * 3))
                        future = get_history_data(
                            item["symbol"],
                            start=start_date.strftime("%Y-%m-%d"),
                            end=end_date.strftime("%Y-%m-%d"),
                            auto_adjust=True,
                        )
                        if future.empty:
                            item["outcome_status"] = "Price data unavailable"
                            pending += 1
                            continue
                        future = future[future.index.date > forecast_date]
                        if len(future) < sessions:
                            item["outcome_status"] = "Awaiting full horizon"
                            pending += 1
                            continue
                        outcome_price = float(future["Close"].iloc[sessions - 1])
                        scored = score_forecast_outcome(
                            item["probability_up"],
                            item["latest_close"],
                            outcome_price
                        )
                        item.update(scored)
                        item["outcome_date"] = str(future.index[sessions - 1].date())
                        item["outcome_status"] = "MATURED"
                        checked += 1
                    except Exception as error:
                        item["outcome_status"] = "Check failed"
                        item["outcome_error"] = str(error)[:180]
                        failed += 1
            persist_workspace_state("forecast_history")
            st.success(f"Outcome check complete: {checked} matured, {pending} awaiting data, {failed} could not be checked.")
            st.rerun()

        matured = [item for item in history_rows if item.get("outcome_status") == "MATURED"]
        if matured:
            avg_realized_brier = float(np.mean([item["realized_brier"] for item in matured]))
            correct = sum(
                1 for item in matured
                if (item["probability_up"] >= 0.5 and item["realized_up"] == 1)
                or (item["probability_up"] < 0.5 and item["realized_up"] == 0)
            )
            m1, m2, m3 = st.columns(3)
            m1.metric("Matured forecasts", len(matured))
            m2.metric("Realized Brier score", f"{avg_realized_brier:.3f}", help="Lower is better; 0 is perfect.")
            m3.metric("Direction hit rate", f"{correct / len(matured) * 100:.1f}%")
            st.caption("These are observed outcomes for forecasts saved in this session. Small samples are noisy and are not proof of future predictive skill.")

        display_columns = [
            "run_time", "symbol", "horizon", "direction", "probability_up",
            "brier_score", "baseline_brier", "calibration_error", "accuracy", "test_count",
            "price_date", "outcome_status", "realized_direction",
            "realized_return_pct", "realized_brier", "outcome_date"
        ]
        history_df = pd.DataFrame(history_rows)
        history_df = history_df[[column for column in display_columns if column in history_df.columns]].copy()
        if "probability_up" in history_df:
            history_df["probability_up"] = (history_df["probability_up"] * 100).round(1).astype(str) + "%"
        for column in ("accuracy",):
            if column in history_df:
                history_df[column] = (history_df[column] * 100).round(1).astype(str) + "%"
        if "realized_return_pct" in history_df:
            history_df["realized_return_pct"] = history_df["realized_return_pct"].map(lambda value: f"{value:.2f}%" if pd.notna(value) else "—")
        if "calibration_error" in history_df:
            history_df["calibration_error"] = history_df["calibration_error"].map(lambda value: f"{value:.3f}" if pd.notna(value) else "—")
        if "realized_brier" in history_df:
            history_df["realized_brier"] = history_df["realized_brier"].map(lambda value: f"{value:.3f}" if pd.notna(value) else "—")
        st.caption("Forecast history table: each row records a saved prediction and its matured outcome, when available.")
        st.table(history_df)
        st.caption("A forecast is scored only after its complete trading-session horizon is available. Outcome checks use subsequent adjusted closing prices from Yahoo Finance.")
        if st.button("Clear session forecast log", type="secondary"):
            st.session_state.forecast_history = []
            persist_workspace_state("forecast_history")
            st.rerun()
    else:
        st.info("No forecast runs have been recorded in this session yet. Run a forecast in Forecast Centre first.")

    st.caption("Forecast history is saved in the active workspace's local SQLite store. Hosted container rebuilds may reset local files. It is an audit log, not proof of predictive skill.")

elif st.session_state.active_page == "Intelligence Trace":

    st.markdown("""
    <div class="hero">
        <div class="hero-kicker">SIGNALDESK AI / EVIDENCE INTELLIGENCE</div>
        <h1>Trace the claim.<br>Challenge the story.</h1>
        <p>Submit a financial claim, attach its source and passage, and inspect transparent screening signals before treating it as fact.</p>
    </div>
    """, unsafe_allow_html=True)

    st.info("This workspace screens text and source metadata. It does not independently fetch, authenticate or fact-check the article. A flag is not proof of falsehood; a clean screen is not proof of truth.")

    with st.form("intelligence_trace_form", clear_on_submit=True):
        trace_claim = st.text_area(
            "What is the financial claim?",
            placeholder="Example: Company XYZ has announced a major acquisition..."
        )
        trace_symbol = st.text_input(
            "Related company or ticker (optional)",
            placeholder="Example: RELIANCE.NS"
        )
        trace_source = st.text_input(
            "Publisher or source title",
            placeholder="Example: Company investor relations announcement"
        )
        trace_url = st.text_input(
            "Original source URL",
            placeholder="https://..."
        )
        trace_excerpt = st.text_area(
            "Exact source passage (optional but recommended)",
            placeholder="Paste the passage that supports or contextualizes the claim."
        )
        trace_submit = st.form_submit_button("Screen this claim", use_container_width=True)

    if trace_submit:
        if not trace_claim.strip():
            st.error("Enter a claim before screening.")
        elif len(trace_claim.strip()) > 500:
            st.error("Keep the financial claim within 500 characters.")
        elif len(trace_source.strip()) > 200:
            st.error("Keep the source title within 200 characters.")
        elif len(trace_excerpt.strip()) > 5000:
            st.error("Keep the source passage within 5,000 characters.")
        elif trace_symbol.strip() and not _valid_optional_symbol(trace_symbol):
            st.error("Enter a valid related ticker or leave that field blank.")
        else:
            screening = screen_claim(
                trace_claim,
                trace_source,
                trace_url,
                trace_excerpt,
                st.session_state.claim_records
            )
            record = {
                "record_id": str(uuid4()),
                "claim": trace_claim.strip(),
                "symbol": trace_symbol.strip().upper(),
                "source_title": trace_source.strip(),
                "source_url": trace_url.strip(),
                "excerpt": trace_excerpt.strip(),
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "screening": screening,
            }
            st.session_state.claim_records.insert(0, record)

            if trace_excerpt.strip() and trace_source.strip() and screening["source_url_format_valid"]:
                st.session_state.evidence_records.append({
                    "record_id": record["record_id"],
                    "claim": record["claim"],
                    "symbol": record["symbol"],
                    "source_title": record["source_title"],
                    "source_url": record["source_url"],
                    "passage": record["excerpt"],
                    "evidence_type": "User-submitted source",
                    "status": "Not reviewed",
                    "created_at": record["created_at"],
                })
            persist_workspace_state("claim_records")
            persist_workspace_state("evidence_records")
            st.rerun()

    st.markdown("---")
    st.subheader("Screening results and claim audit trail")
    trace_records = st.session_state.get("claim_records", [])

    if not trace_records:
        st.info("No claims submitted yet. Add a claim above to create the first intelligence trace.")
    else:
        t1, t2, t3 = st.columns(3)
        t1.metric("Claims submitted", len(trace_records))
        t2.metric("Need review", sum(1 for item in trace_records if item["screening"]["screening_label"] != "NO RULES TRIGGERED"))
        t3.metric("Possible duplicates", sum(1 for item in trace_records if item["screening"].get("duplicate")))

        for item in trace_records:
            screening = item["screening"]
            with st.expander(f"{screening['screening_label']} · {item['claim'][:100]}"):
                st.caption(f"Submitted: {item['created_at']} · Related symbol: {item['symbol'] or 'Not specified'}")
                st.markdown(f"**Source:** {item['source_title'] or 'Not supplied'}")
                if item["source_url"] and screening["source_url_format_valid"] and validate_source_url(item["source_url"])[0]:
                    st.link_button("Open submitted source", item["source_url"])
                elif item["source_url"]:
                    st.caption("Submitted source URL is not in an accepted format and is not linked.")
                if item["excerpt"]:
                    st.markdown("**Submitted passage**")
                    st.write(item["excerpt"])
                if screening["flags"]:
                    for flag in screening["flags"]:
                        if flag["severity"] == "high":
                            st.error(flag["message"])
                        else:
                            st.warning(flag["message"])
                else:
                    st.success("No configured screening rule was triggered. Independent verification is still required.")
                st.caption(screening["disclaimer"])

        if st.button("Re-screen all submitted claims"):
            for item in st.session_state.claim_records:
                others = [other for other in st.session_state.claim_records if other["record_id"] != item["record_id"]]
                item["screening"] = screen_claim(
                    item["claim"], item["source_title"], item["source_url"],
                    item["excerpt"], others
                )
            persist_workspace_state("claim_records")
            st.rerun()

    st.caption("Claim and evidence records are saved in the active workspace's local SQLite store. Hosted container rebuilds may reset local files. Source URLs are format-checked only; the app does not fetch their contents.")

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

        with st.spinner("Collecting and screening headlines..."):
            articles = get_news_entries(f"{symbol} stock finance company", limit=20)

        if not articles:
            st.warning(
                "No news articles were found. Try another company "
                "name or stock symbol."
            )

        else:
            suspicious_terms = [
                "guaranteed profit",
                "100% return",
                "insider secret",
                "buy immediately",
                "multibagger guaranteed",
                "risk free",
                "stock will explode",
                "confirmed fraud",
                "company is bankrupt",
                "breaking scandal"
            ]

            cluster_analysis = analyze_headline_clusters([
                {
                    "headline": item.get("title", "Untitled article"),
                    "link": (item.get("source") or {}).get("href") or item.get("link", ""),
                }
                for item in articles
            ])
            cluster_by_headline = {
                item["headline"]: item
                for item in cluster_analysis["articles"]
            }
            suspicious_terms = [
                "guaranteed profit", "100% return", "insider secret",
                "buy immediately", "multibagger guaranteed", "risk free",
                "stock will explode", "confirmed fraud", "company is bankrupt",
                "breaking scandal",
            ]
            reviewed_articles = []
            seen_headlines = set()

            for article in articles:

                headline = article.get("title", "Untitled article")
                headline_lower = headline.lower()

                source_info = article.get("source") or {}
                source_name = source_info.get(
                    "title", "Source not identified"
                )

                article_link = article.get("link", "")
                domain = cluster_by_headline.get(headline, {}).get("domain", "")

                flags = []
                for term in suspicious_terms:
                    if term in headline_lower:
                        flags.append(f"Contains suspicious phrase: '{term}'")

                normalized_headline = " ".join(headline_lower.split())
                if normalized_headline in seen_headlines:
                    flags.append("Duplicate headline within this scan")
                seen_headlines.add(normalized_headline)

                for flag_code in cluster_by_headline.get(headline, {}).get("flags", []):
                    if flag_code == "SIMILAR_HEADLINE_ACROSS_DISTINCT_PUBLISHERS":
                        flags.append(
                            "Similar headline appears across distinct publishers; "
                            "this may be syndication, not independent confirmation."
                        )
                    elif flag_code == "SOURCE_CONCENTRATION":
                        flags.append("More than half of scanned items come from this one domain.")

                if not domain:
                    flags.append("Source link is missing or has no valid host")

                if source_name == "Source not identified":
                    flags.append("Publisher is not identified")

                reviewed_articles.append({
                    "headline": headline,
                    "source": source_name,
                    "domain": domain,
                    "link": article_link,
                    "flags": flags
                })

            total_articles = len(reviewed_articles)

            flagged_articles = [
                article for article in reviewed_articles
                if article["flags"]
            ]

            unique_sources = len(set(
                article["domain"]
                for article in reviewed_articles
                if article["domain"]
            ))

            col1, col2, col3 = st.columns(3)

            col1.metric("Articles scanned", total_articles)
            col2.metric("Flagged for review", len(flagged_articles))
            col3.metric("Unique domains", unique_sources)

            if cluster_analysis["cross_source_repetition_detected"]:
                st.warning(
                    "Cross-publisher repetition detected. Similar headlines may "
                    "come from syndication or a shared release; do not count them "
                    "as independent confirmation without checking original reporting."
                )
            st.caption(cluster_analysis["interpretation"])
            st.caption(cluster_analysis["disclaimer"])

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
                        f"Domain: {article['domain'] or 'Unknown'}"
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
                "Current version: headline-based screening using "
                "Google News RSS. It does not verify article contents, "
                "publisher credibility or coordinated manipulation."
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

    if "evidence_records" not in st.session_state:
        st.session_state.evidence_records = []

    st.subheader("➕ Add a new evidence record")

    with st.form("evidence_record_form"):

        claim = st.text_area(
            "Financial claim",
            placeholder="Example: The company reported higher revenue..."
        )

        evidence_symbol = st.text_input(
            "Related company or ticker (optional)",
            placeholder="Example: TCS.NS"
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

        elif len(claim.strip()) > 500:
            st.error("Keep the financial claim within 500 characters.")

        elif not source_title.strip():
            st.error("Please enter the source title.")

        elif len(source_title.strip()) > 200:
            st.error("Keep the source title within 200 characters.")

        elif not validate_source_url(source_url)[0]:
            st.error("Please enter a complete http:// or https:// source URL.")

        elif evidence_symbol.strip() and not _valid_optional_symbol(evidence_symbol):
            st.error("Enter a valid related ticker or leave that field blank.")
        elif len(passage.strip()) > 5000:
            st.error("Keep the source passage within 5,000 characters.")

        elif not passage.strip():
            st.error("Please add the relevant source passage.")

        else:

            record = {
                "record_id": str(uuid4()),
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "claim": claim.strip(),
                "symbol": evidence_symbol.strip().upper(),
                "source_title": source_title.strip(),
                "source_url": source_url.strip(),
                "passage": passage.strip(),
                "evidence_type": evidence_type,
                "status": evidence_status
            }

            st.session_state.evidence_records.append(record)
            persist_workspace_state("evidence_records")

            st.success("Evidence record saved!")
            st.rerun()

    st.markdown("---")

    st.subheader("📂 Evidence Library")

    records = st.session_state.evidence_records

    total = len(records)

    evidence_summary = summarize_evidence(records)
    supported = evidence_summary["counts"]["Supports the claim"]
    contradicted = evidence_summary["counts"]["Contradicts the claim"]

    col1, col2, col3 = st.columns(3)

    col1.metric("Total records", total)
    col2.metric("Supporting records", supported)
    col3.metric("Contradicting records", contradicted)
    st.info(f"Evidence balance: {evidence_summary['balance']}. {evidence_summary['note']}")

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
                item["claim"] + " " + item["source_title"] + " " + item.get("symbol", "")
            ).lower()
        ]

        for index, item in enumerate(filtered_records):

            with st.expander(
                f"{index + 1}. {item['claim']}"
            ):

                st.markdown(f"**Source:** {item['source_title']}")
                st.caption(f"Related symbol: {item.get('symbol') or 'Not specified'}")

                st.markdown(f"**Type:** {item['evidence_type']}")

                st.markdown(f"**Assessment:** {item['status']}")

                st.markdown("**Relevant passage:**")

                st.write(item["passage"])

                if validate_source_url(item["source_url"])[0]:
                    st.link_button("Open original source", item["source_url"])

        if st.button(
            "🗑️ Clear Evidence Library",
            type="secondary"
        ):

            st.session_state.evidence_records = []
            persist_workspace_state("evidence_records")

            st.success("Evidence library cleared.")
            st.rerun()

    st.markdown("---")

    st.caption(
        "Evidence records are saved in the active workspace's local SQLite store. "
        "Hosted container rebuilds may reset local files. Assessments are user-entered "
        "and are not independently verified by this module."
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
            history = get_history_data(symbol, period="5d")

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
            "Sector": details.get("sector", "Other / Unclassified"),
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
            sector_options = [
                "Technology", "Financial Services", "Energy", "Consumer",
                "Healthcare", "Industrials", "Materials", "Utilities",
                "Telecom", "Other / Unclassified"
            ]
            existing_sector = positions.get(buy_symbol, {}).get("sector", "Other / Unclassified")
            sector_index = sector_options.index(existing_sector) if existing_sector in sector_options else len(sector_options) - 1
            buy_sector = st.selectbox(
                "Sector classification (manual)",
                sector_options,
                index=sector_index,
                help="Choose the sector yourself. SignalDesk does not automatically verify sector classifications."
            )

            buy_clicked = st.form_submit_button(
                "Buy with Virtual Money",
                use_container_width=True
            )

        if buy_clicked:

            buy_price = get_paper_price(buy_symbol)

            if buy_price is None:
                st.error(
                    "Could not retrieve a price. "
                    "Check the stock symbol and try again."
                )

            else:

                trade_cost = buy_price * buy_quantity

                current_position = positions.get(
                    buy_symbol,
                    {
                        "quantity": 0,
                        "average_price": 0.0,
                        "sector": buy_sector
                    }
                )

                old_quantity = current_position["quantity"]
                current_sector = current_position.get("sector", "Other / Unclassified")
                if old_quantity > 0 and current_sector not in ("Other / Unclassified", buy_sector):
                    st.error(
                        f"{buy_symbol} is already assigned to {current_sector}. "
                        "Sell the existing position before assigning it to a different sector."
                    )
                    st.stop()
                assigned_sector = buy_sector if current_sector == "Other / Unclassified" else current_sector

                # Apply stock and manually classified sector limits from Risk Manager.
                max_stock_exposure = float(
                    st.session_state.get("risk_max_stock_exposure", 20)
                )
                current_position_value = (
                    current_position["quantity"] * buy_price
                )
                max_sector_exposure = float(
                    st.session_state.get("risk_max_sector_exposure", 40)
                )
                current_sector_value = current_position_value
                for other_symbol, other_details in positions.items():
                    if other_symbol == buy_symbol:
                        continue
                    if other_details.get("sector", "Other / Unclassified") == assigned_sector:
                        other_price = get_paper_price(other_symbol) or other_details["average_price"]
                        current_sector_value += other_details["quantity"] * other_price

                trade_check = evaluate_buy_order(
                    trade_cost=trade_cost,
                    available_cash=cash,
                    current_stock_value=current_position_value,
                    current_sector_value=current_sector_value,
                    portfolio_value=total_portfolio_value,
                    max_stock_exposure_pct=max_stock_exposure,
                    max_sector_exposure_pct=max_sector_exposure,
                )

                if not trade_check["approved"]:
                    for reason in trade_check["reasons"]:
                        st.error(reason)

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
                        "average_price": new_average,
                        "sector": assigned_sector
                    }

                    st.session_state.paper_cash -= trade_cost

                    st.session_state.paper_transactions.append({
                        "Action": "BUY",
                        "Symbol": buy_symbol,
                        "Quantity": buy_quantity,
                        "Price": round(buy_price, 2),
                        "Value": round(trade_cost, 2)
                    })
                    persist_workspace_state("paper_cash")
                    persist_workspace_state("paper_positions")
                    persist_workspace_state("paper_transactions")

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
                    try:
                        sell_check = evaluate_sell_order(
                            positions[sell_symbol]["quantity"],
                            sell_quantity,
                            sell_price,
                        )
                    except ValueError as error:
                        st.error(str(error))
                    else:
                        sale_value = sell_check["sale_value"]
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
                        persist_workspace_state("paper_cash")
                        persist_workspace_state("paper_positions")
                        persist_workspace_state("paper_transactions")
                        st.success("Paper sell completed!")
                        st.rerun()

    st.markdown("---")

    # Holdings table
    st.subheader("📦 Your Holdings")

    if portfolio_rows:

        holdings_df = pd.DataFrame(portfolio_rows)

        st.caption("Holdings table: symbols, quantities, average costs and current paper-position values.")
        st.table(holdings_df)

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

        st.caption("Portfolio allocation chart. The table above lists the cash and holding values represented by each bar.")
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

        st.caption("Transaction table: the recorded simulated buys and sells in this paper portfolio.")
        st.table(transaction_df)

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
                persist_workspace_state("paper_cash")
                persist_workspace_state("paper_positions")
                persist_workspace_state("paper_transactions")

                st.success("Paper portfolio reset successfully.")

                st.rerun()

            else:

                st.error("Please confirm before resetting.")

    st.caption(
        "Educational simulation only. No real orders are placed. "
        "Market prices may be delayed. Portfolio state is saved to a local "
        "workspace SQLite file; hosted container rebuilds may reset that file."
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

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        max_stock_exposure = st.number_input(
            "Maximum single-stock exposure (%)",
            min_value=5,
            max_value=100,
            step=5,
            key="risk_max_stock_exposure"
        )
        persist_workspace_state("risk_max_stock_exposure")

    with col2:
        max_sector_exposure = st.number_input(
            "Maximum sector exposure (%)",
            min_value=10,
            max_value=100,
            step=5,
            key="risk_max_sector_exposure"
        )
        persist_workspace_state("risk_max_sector_exposure")

    with col3:
        stress_loss = st.selectbox(
            "Stress test scenario",
            [-5, -10, -15, -20, -30],
            index=1,
            format_func=lambda x: f"{x}% market fall"
        )

    with col4:
        risk_free_rate = st.number_input(
            "Annual risk-free assumption (%)",
            min_value=0.0,
            max_value=20.0,
            value=0.0,
            step=0.25
        )

    st.caption("Single-stock and manually assigned sector limits are shared with Paper Portfolio and enforced when new buy orders are submitted. Sector labels are user-selected, not automatically verified.")

    st.markdown("---")

    # Retrieve holdings and prices
    risk_rows = []
    risk_return_series = {}
    total_holdings_value = 0.0

    for symbol, details in positions.items():

        quantity = details["quantity"]
        average_price = details["average_price"]

        try:

            history = get_history_data(symbol, period="1y")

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

        market_value = quantity * current_price
        risk_return_series[symbol] = daily_returns.rename(symbol)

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
            "Sector": details.get("sector", "Other / Unclassified"),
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

        st.caption("Risk table: position values, costs and estimated exposure used in the portfolio risk review.")
        st.table(risk_df.round(2))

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

        sector_summary = (
            risk_df.groupby("Sector", dropna=False)["Market Value"]
            .sum()
            .sort_values(ascending=False)
            .rename("Market Value")
            .to_frame()
        )
        sector_summary["Exposure (%)"] = (
            sector_summary["Market Value"] / total_value * 100 if total_value else 0
        )
        st.subheader("🏷️ Sector Exposure")
        st.caption("Sector exposure table: estimated portfolio value and percentage by manually assigned sector.")
        st.table(sector_summary.round(2))
        for sector_name, sector_row in sector_summary.iterrows():
            if sector_row["Exposure (%)"] > max_sector_exposure:
                st.error(
                    f"{sector_name} exposure is {sector_row['Exposure (%)']:.1f}%, "
                    f"above your {max_sector_exposure:.0f}% sector limit."
                )
            else:
                st.success(
                    f"{sector_name} exposure is within your "
                    f"{max_sector_exposure:.0f}% sector limit."
                )
        st.caption("Sector labels are manually selected during paper buys. They are not automatically sourced or verified.")

        # Static-current-weight portfolio return proxy
        st.markdown("---")
        st.subheader("📉 Portfolio performance and risk")

        has_complete_history = (
            bool(positions)
            and all(len(series) > 2 for series in risk_return_series.values())
        )

        if has_complete_history:
            combined_returns = pd.concat(
                [risk_return_series[symbol] for symbol in positions],
                axis=1,
                join="inner"
            ).dropna()

            if len(combined_returns) >= 30:
                current_weights = {
                    row["Symbol"]: (
                        row["Market Value"] / total_value if total_value else 0.0
                    )
                    for row in risk_rows
                }

                portfolio_returns = pd.Series(0.0, index=combined_returns.index)
                for symbol in positions:
                    portfolio_returns = (
                        portfolio_returns
                        + combined_returns[symbol] * current_weights.get(symbol, 0.0)
                    )

                equity_index = (1 + portfolio_returns).cumprod()
                drawdown = (
                    equity_index / equity_index.cummax() - 1
                ) * 100

                daily_risk_free = (
                    (1 + risk_free_rate / 100) ** (1 / 252) - 1
                )
                excess_returns = portfolio_returns - daily_risk_free
                return_volatility = float(portfolio_returns.std())

                sharpe_ratio = (
                    float(excess_returns.mean() / return_volatility * (252 ** 0.5))
                    if return_volatility > 0 else None
                )
                maximum_drawdown = float(drawdown.min())

                risk_metric_a, risk_metric_b = st.columns(2)
                risk_metric_a.metric(
                    "Approx. annualised Sharpe",
                    f"{sharpe_ratio:.2f}" if sharpe_ratio is not None else "N/A"
                )
                risk_metric_b.metric(
                    "Proxy maximum drawdown",
                    f"{maximum_drawdown:.2f}%"
                )

                st.caption("Equity growth chart: estimated growth of one rupee using current portfolio weights over the shared historical window.")
                st.line_chart(
                    equity_index.rename("Growth of ₹1 (proxy)"),
                    use_container_width=True
                )
                st.caption("Drawdown chart: percentage decline from the previous running peak. Negative values represent drawdowns.")
                st.line_chart(
                    drawdown.rename("Drawdown (%)"),
                    use_container_width=True
                )
                st.caption(
                    "Approximation: current portfolio weights are held constant over the overlapping "
                    "historical return window; cash is assumed to earn 0%; the selected annual risk-free "
                    "assumption is used only in Sharpe calculation. This does not reconstruct actual "
                    "trade dates, deposits, withdrawals or rebalancing."
                )
            else:
                st.info("At least 30 overlapping daily return observations are needed for the portfolio risk proxy.")
        else:
            st.info(
                "Portfolio Sharpe and drawdown need usable one-year price history for every current holding."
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
        "Sector labels are manually selected and are not automatically verified."
    )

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
<div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin:2px 0 18px;">
    <div>
        <div class="signal-kicker">SIGNALDESK AI / RESEARCH WORKSPACE</div>
        <div style="font-size:13px;color:#52647b;margin-top:5px;">{now} · Evidence before conviction</div>
    </div>
    <span class="signal-pill">✦ EVIDENCE-FIRST INTELLIGENCE</span>
</div>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
    <div class="hero-orb"></div>
    <div class="hero-kicker">THE NEXT GENERATION OF FINANCIAL RESEARCH</div>
    <h1>Don't just follow the signal.<br>Interrogate the evidence.</h1>
    <p>
        SignalDesk brings market research, claim screening, competing perspectives,
        probability-based forecasts and paper-portfolio risk into one transparent workflow.
        Every conclusion should be questioned. Every source should be traceable.
    </p>
    <div style="display:flex;gap:9px;flex-wrap:wrap;margin-top:18px;">
        <span class="signal-pill">SOURCE-AWARE</span>
        <span class="signal-pill">UNCERTAINTY-LED</span>
        <span class="signal-pill">PAPER-TRADING ONLY</span>
    </div>
</div>
""", unsafe_allow_html=True)

hero_action_a, hero_action_b, hero_action_c = st.columns([1, 1, 1.2])
with hero_action_a:
    st.button("⌕  Start company research", key="hero_start_research", use_container_width=True,
              on_click=navigate_to_page, args=("AI Research",))
with hero_action_b:
    st.button("◎  Inspect a claim", key="hero_claim_review", use_container_width=True,
              on_click=navigate_to_page, args=("Intelligence Trace",))
with hero_action_c:
    st.button("↗  Open the forecast centre", key="hero_forecast", use_container_width=True,
              on_click=navigate_to_page, args=("Forecast Centre",))

st.markdown('<h2 class="section-heading">A research desk built around trust</h2>', unsafe_allow_html=True)
pillar_cols = st.columns(4)
pillars = [
    ("10", "Connected workspaces", "A single flow from research to portfolio risk."),
    ("Evidence-first", "Claim intelligence", "Source passages stay visible beside conclusions."),
    ("Walk-forward", "Forecast evaluation", "Chronological testing with benchmark comparison."),
    ("Paper-only", "Risk-aware practice", "Explore decisions without placing real orders.")
]
for col, item in zip(pillar_cols, pillars):
    with col:
        st.markdown(f"""
        <div class="signal-stat">
            <span>{item[1].upper()}</span>
            <strong>{item[0]}</strong>
            <span>{item[2]}</span>
        </div>
        """, unsafe_allow_html=True)

# PROMPTWAVES: make requirement coverage and honest limitations visible to judges.
with st.expander("PromptWaves requirement coverage — implementation and boundaries", expanded=False):
    st.markdown("""
    | Requirement | What judges can inspect in SignalDesk | Current boundary |
    |---|---|---|
    | **Research** | AI Research combines available price history, technical indicators, headlines and submitted evidence. | This is not a complete fundamental-research terminal; provider data can be delayed or unavailable. |
    | **Debates** | Bull, Bear, Skeptic and Judge perspectives are available through the debate workflow. | Role prompts use one configured model; perspectives are not independent models or independent evidence verification. |
    | **Forecasts** | Forecast Centre reports direction, probability, chronological walk-forward metrics and reliability-bin calibration diagnostics; Forecast History scores matured outcomes. | The model is experimental. Its probabilities are not proven calibrated and do not promise returns. |
    | **Citations** | Evidence records preserve source title, URL, passage and record ID; AI citation IDs are limited to records sent in the bounded context. | Users submit sources; destinations and passages are not independently authenticated, and not every generated statement has a verified citation. |
    | **Manipulation resistance** | Screening flags pressure language, duplicate claims, repeated headlines, unsafe source URL shapes and instruction-like source text. | These are review signals, not proof of falsehood, coordination or publisher reliability. |
    | **Risk management** | Paper Portfolio validates buy limits and sell quantities before virtual balance changes; Risk Manager shows stress scenarios. | No real orders. Sector labels are manual; stress scenarios are simplified and do not guarantee loss limits. |
    | **Explainability** | The workspace provides plain-language context, chart descriptions, forecast metrics and visible limitations. | The current interface is English-only and does not provide voice or regional-language explanations. |
    | **Guardrails** | Educational-use disclosures, experimental-forecast warnings and paper-only trading are built into the workflow. | SignalDesk is a prototype, not a regulated investment service or personalized financial adviser. |
    """)
    st.caption("A requirement is not treated as fully solved just because a related screen exists. Use the boundaries above when evaluating the prototype.")

st.markdown('<h2 class="section-heading">Find a company to investigate</h2>', unsafe_allow_html=True)
with st.form("stock_search_form"):
    search_col, button_col = st.columns([4, 1])
    with search_col:
        stock_symbol = st.text_input(
            "Company or stock symbol",
            value=st.session_state.get("selected_stock", ""),
            placeholder="Try RELIANCE.NS, TCS.NS, INFY.NS or AAPL..."
        )
    with button_col:
        st.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
        start_research = st.form_submit_button("Start research →", use_container_width=True)
    if start_research:
        try:
            cleaned_symbol = normalize_ticker_symbol(stock_symbol)
        except ValueError as error:
            st.error(str(error))
        else:
            st.session_state.selected_stock = cleaned_symbol
            navigate_to_page("AI Research")
            st.rerun()

st.caption("For NSE listings, use the .NS suffix (for example, RELIANCE.NS). Quotes are provided by Yahoo Finance and may be delayed or unavailable.")

st.markdown('<h2 class="section-heading">Market pulse</h2>', unsafe_allow_html=True)
st.caption("Latest available index quotes · Not an execution feed or investment recommendation.")
market_cols = st.columns(4)
market_items = [("NIFTY 50", "^NSEI"), ("SENSEX", "^BSESN"), ("S&P 500", "^GSPC"), ("NASDAQ", "^IXIC")]
dashboard_symbols = tuple(dict.fromkeys(
    [symbol for _, symbol in market_items] + list(st.session_state.watchlist)
))
with st.spinner("Loading the market snapshot..."):
    dashboard_quotes = get_market_quote_batch(dashboard_symbols)

for col, item in zip(market_cols, market_items):
    with col:
        show_market_card(
            item[0], item[1],
            dashboard_quotes.get(item[1], (None, None, None)),
        )

st.markdown('<h2 class="section-heading">Your research desk</h2>', unsafe_allow_html=True)
left_col, right_col = st.columns([1.45, 1])

with left_col:
    st.markdown("""
    <div class="panel">
        <div class="panel-title">◈ NIFTY 50 market explorer</div>
        <div class="panel-subtitle">One-month historical closing-price view · Source: Yahoo Finance</div>
    </div>
    """, unsafe_allow_html=True)
    chart_data = get_chart_data("^NSEI")
    if not chart_data.empty:
        st.caption("Chart description: one month of NIFTY 50 daily closing prices. The market cards above provide the latest available quote and daily change.")
        st.line_chart(chart_data, y="Close", use_container_width=True)
    else:
        st.warning("The market chart is temporarily unavailable. Other research tools remain accessible.")

    st.markdown("""
    <div class="panel">
        <div class="panel-title">The SignalDesk decision path</div>
        <div class="panel-subtitle">A visible chain from raw information to a reviewable decision</div>
        <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:16px;">
            <div class="workflow-card"><div class="step">01 / CAPTURE</div><h4>Collect the claim</h4><p>Record the exact headline, ticker, source and relevant passage.</p></div>
            <div class="workflow-card"><div class="step">02 / SCREEN</div><h4>Challenge the source</h4><p>Flag urgency, promotional language, duplicates and suspicious instructions.</p></div>
            <div class="workflow-card"><div class="step">03 / ASSESS</div><h4>Review the evidence</h4><p>Keep supporting, contradicting and unreviewed material distinct.</p></div>
            <div class="workflow-card"><div class="step">04 / QUANTIFY</div><h4>Measure uncertainty</h4><p>Compare forecasts and inspect portfolio exposure and stress scenarios.</p></div>
        </div>
    </div>
    """, unsafe_allow_html=True)

with right_col:
    st.markdown("""
    <div class="panel">
        <div class="panel-title">★ Watchlist</div>
        <div class="panel-subtitle">Your selected companies at a glance</div>
    </div>
    """, unsafe_allow_html=True)
    new_watch = st.text_input("Add a stock symbol", placeholder="Example: WIPRO.NS", key="new_watch_input")
    if st.button("＋ Add to watchlist", use_container_width=True, key="add_watchlist_dashboard"):
        if new_watch:
            try:
                new_watch = normalize_ticker_symbol(new_watch)
            except ValueError as error:
                st.error(str(error))
            else:
                if new_watch not in st.session_state.watchlist:
                    if len(st.session_state.watchlist) >= 20:
                        st.warning("The watchlist is limited to 20 symbols to keep market-data requests responsive.")
                    else:
                        st.session_state.watchlist.append(new_watch)
                        persist_workspace_state("watchlist")
                        st.rerun()
                else:
                    st.warning("This stock is already in your watchlist.")
    if st.session_state.watchlist:
        for i, stock in enumerate(st.session_state.watchlist):
            price, change, percent = dashboard_quotes.get(
                stock, (None, None, None)
            )
            if price is None:
                price_text, change_text, change_class = "Price unavailable", "—", "neutral"
            else:
                price_text = f"₹{price:,.2f}"
                change_text = f"{percent:+.2f}%"
                change_class = "positive" if percent >= 0 else "negative"
            st.markdown(f"""
            <div class="stock-chip">
                <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;">
                    <div><div class="stock-symbol">{escape(stock)}</div><div class="stock-note">{price_text}</div></div>
                    <div class="{change_class}" style="font-weight:800;">{change_text}</div>
                </div>
            </div>
            """, unsafe_allow_html=True)
            if st.button("Remove " + stock, key=f"remove_{i}"):
                st.session_state.watchlist.remove(stock)
                persist_workspace_state("watchlist")
                st.rerun()
    else:
        st.info("Your watchlist is empty. Add a symbol to begin.")

    st.markdown("""
    <div class="panel">
        <div class="panel-title">What makes this different?</div>
        <div style="color:#52647b;font-size:13px;line-height:1.9;">
            ✓ Sources and passages stay visible<br>
            ✓ Suspicious claims are flagged, not declared false<br>
            ✓ Forecasts are estimates, not promises<br>
            ✓ Risk scenarios are explained<br>
            ✓ Real-money trading is disabled
        </div>
    </div>
    """, unsafe_allow_html=True)

st.markdown('<h2 class="section-heading">Explore the intelligence workspaces</h2>', unsafe_allow_html=True)
feature_cols = st.columns(3)
features = [
    ("01", "Research & evidence", "Explore a company and inspect the source material linked to its research.", "AI Research"),
    ("02", "Bull / bear debate", "Compare rule-based bullish, bearish and neutral perspectives before the judge summary.", "Agent Debate"),
    ("03", "News integrity", "Screen headlines and submitted claims for manipulation signals and missing context.", "News Verification"),
    ("04", "Forecast accountability", "Review walk-forward metrics and check matured forecast outcomes.", "Forecast History"),
    ("05", "Paper portfolio", "Simulate positions with virtual capital and inspect your holdings.", "Paper Portfolio"),
    ("06", "Risk manager", "Explore concentration, historical volatility and illustrative stress scenarios.", "Risk Manager")
]
for idx, feature in enumerate(features):
    with feature_cols[idx % 3]:
        st.markdown(f"""
        <div class="panel" style="min-height:150px;">
            <div class="signal-kicker">{feature[0]} / WORKSPACE</div>
            <div class="panel-title" style="margin-top:9px;">{feature[1]}</div>
            <div class="panel-subtitle" style="line-height:1.7;margin-top:7px;">{feature[2]}</div>
        </div>
        """, unsafe_allow_html=True)
        st.button("Open workspace →", key=f"workspace_{feature[3]}", use_container_width=True,
                  on_click=navigate_to_page, args=(feature[3],))

st.markdown("""
<hr>
<div class="footer">
    <b>SIGNALDESK AI</b> &nbsp; · &nbsp; Intelligence over speculation.<br>
    Educational research prototype only. Not investment advice. Forecasts are experimental estimates.
    No real-money trading is supported. Market data may be delayed or unavailable.
</div>
""", unsafe_allow_html=True)
