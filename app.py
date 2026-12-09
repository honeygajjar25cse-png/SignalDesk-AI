import feedparser
from urllib.parse import quote
import streamlit as st
import yfinance as yf
import pandas as pd
from datetime import datetime

# -----------------------------------------
# PAGE CONFIGURATION
# -----------------------------------------

st.set_page_config(
    page_title="SignalDesk AI | Research Terminal",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# -----------------------------------------
# SESSION STATE
# -----------------------------------------

if "watchlist" not in st.session_state:
    st.session_state.watchlist = ["RELIANCE.NS", "TCS.NS", "INFY.NS"]

if "selected_stock" not in st.session_state:
    st.session_state.selected_stock = ""

if "active_page" not in st.session_state:
    st.session_state.active_page = "Dashboard"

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

    pages = [
        "Dashboard",
        "AI Research",
        "Agent Debate",
        "Forecast Centre",
        "News Verification",
        "Evidence Centre",
        "Paper Portfolio",
        "Risk Manager",
        "Forecast History"
    ]

    selected_page = st.radio(
        "Navigation",
        pages,
        index=pages.index(st.session_state.active_page),
        label_visibility="collapsed"
    )

    st.session_state.active_page = selected_page

    st.divider()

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

# -----------------------------------------
# PAGE ROUTING
# -----------------------------------------

if st.session_state.active_page != "Dashboard":
    st.markdown(f"""
    <div class="hero">
        <div class="hero-kicker">SIGNALDESK AI WORKSPACE</div>
        <h1>{st.session_state.active_page}</h1>
        <p>This section is part of the SignalDesk AI platform. We will build and connect this module to the home dashboard next.</p>
    </div>
    """, unsafe_allow_html=True)

    st.info(
        f"You selected **{st.session_state.active_page}**. "
        "For now, this is a navigation placeholder. The complete dashboard is available from the sidebar."
    )

    if st.button("← Back to Dashboard"):
        st.session_state.active_page = "Dashboard"
        st.rerun()

    st.stop()

# -----------------------------------------
# PAGE ROUTING
# -----------------------------------------

if st.session_state.active_page == "AI Research":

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
        if research_symbol.strip():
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

        if news_entries:
            for article in news_entries:
                headline = article.get("title", "Untitled article")
                article_link = article.get("link", "")
                published = article.get("published", "Date unavailable")
                source = article.get("source", {}).get("title", "News source")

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

        st.caption(
            "Data may be delayed or incomplete. Technical indicators use historical "
            "prices and do not establish future performance. Educational research only."
        )

    if st.button("← Back to Dashboard"):
        st.session_state.active_page = "Dashboard"
        st.rerun()

# -----------------------------------------
# AGENT DEBATE ROOM
# -----------------------------------------

elif st.session_state.active_page == "Agent Debate":

    st.markdown("""
    <div class="hero">
        <div class="hero-kicker">SIGNALDESK AI / INTELLIGENCE ARENA</div>
        <h1>Four perspectives.<br>One final verdict.</h1>
        <p>Let independent research perspectives challenge one another.
        Explore opportunities, question risks and reach an evidence-based conclusion.</p>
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
        if debate_symbol.strip():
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
                '<div class="section-heading">🤖 Meet your research agents</div>',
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
                            ● ANALYSIS COMPLETE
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

            # JUDGE VERDICT
            st.markdown(
                '<div class="section-heading">👑 Judge Agent — Final verdict</div>',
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
                "Important: These agents are currently rule-based technical "
                "analysis modules, not independent AI language models. "
                "The agreement indicator is not a forecast probability or "
                "a measure of calibrated confidence."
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

    if st.button("← Back to Dashboard"):
        st.session_state.active_page = "Dashboard"
        st.rerun()

# -----------------------------------------
# FORECAST CENTRE
# -----------------------------------------

elif st.session_state.active_page == "Forecast Centre":

    st.markdown("""
    <div class="hero">
        <div class="hero-kicker">SIGNALDESK AI / PREDICTIVE INTELLIGENCE</div>
        <h1>See beyond<br>the market.</h1>
        <p>Explore possible market directions, historical momentum,
        forecast scenarios and the evidence behind every estimate.</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown(
        '<div class="section-heading">🎯 Configure your forecast</div>',
        unsafe_allow_html=True
    )

    with st.form("forecast_form"):
        c1, c2 = st.columns([3, 1])

        with c1:
            forecast_symbol = st.text_input(
                "Stock symbol",
                value=st.session_state.selected_stock or "RELIANCE.NS"
            )

        with c2:
            horizon = st.selectbox(
                "Forecast period",
                ["1 Week", "4 Weeks", "3 Months"]
            )

        generate_forecast = st.form_submit_button(
            "Generate Forecast ✦",
            use_container_width=True
        )

    if generate_forecast:
        if forecast_symbol.strip():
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

        days_map = {
            "1 Week": 5,
            "4 Weeks": 20,
            "3 Months": 60
        }

        forecast_days = days_map[horizon]

        with st.spinner("Analysing historical market behaviour..."):
            try:
                history = yf.Ticker(symbol).history(period="2y")
            except Exception:
                history = pd.DataFrame()

        if history.empty or len(history) < 30:

            st.error("Not enough historical data to generate a forecast.")

        else:

            close = history["Close"].dropna()

            latest = float(close.iloc[-1])
            previous = float(close.iloc[-6]) if len(close) >= 6 else latest

            daily_returns = close.pct_change().dropna()

            recent_returns = daily_returns.tail(30)

            recent_momentum = (
                float(close.iloc[-1] / close.iloc[-21] - 1)
                if len(close) > 21 else 0
            )

            volatility = float(daily_returns.tail(30).std())

            # SIMPLE HISTORICAL TREND MODEL
            average_daily_return = float(recent_returns.mean())

            # Clip extreme returns to reduce the effect of outliers.
            average_daily_return = max(
                min(average_daily_return, 0.03), -0.03
            )

            estimated_return = (
                (1 + average_daily_return) ** forecast_days
            ) - 1

            projected_price = latest * (1 + estimated_return)

            # Direction based on historical average.
            if estimated_return > 0.005:
                direction = "BULLISH"
                direction_color = "#39d6a0"
            elif estimated_return < -0.005:
                direction = "BEARISH"
                direction_color = "#ff7185"
            else:
                direction = "NEUTRAL"
                direction_color = "#f3c66b"

            # A simple, uncalibrated directional score.
            # This is deliberately not called a probability.
            signal_strength = min(
                90,
                max(
                    50,
                    50 + abs(average_daily_return) /
                    (volatility + 0.000001) * 10
                )
            )

            estimated_volatility = volatility * (forecast_days ** 0.5)

            upper_price = latest * (
                1 + estimated_return + estimated_volatility
            )

            lower_price = latest * (
                1 + estimated_return - estimated_volatility
            )

            st.markdown(
                '<div class="section-heading">🔮 Forecast results</div>',
                unsafe_allow_html=True
            )

            a, b, c, d = st.columns(4)

            with a:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-name">MARKET DIRECTION</div>
                    <div class="metric-value" style="color:{direction_color};">
                        {direction}
                    </div>
                    <div class="metric-change neutral">{horizon}</div>
                </div>
                """, unsafe_allow_html=True)

            with b:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-name">LATEST PRICE</div>
                    <div class="metric-value">₹{latest:,.2f}</div>
                    <div class="metric-change neutral">Latest available close</div>
                </div>
                """, unsafe_allow_html=True)

            with c:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-name">MODEL ESTIMATE</div>
                    <div class="metric-value">₹{projected_price:,.2f}</div>
                    <div class="metric-change neutral">Illustrative estimate</div>
                </div>
                """, unsafe_allow_html=True)

            with d:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-name">ESTIMATED CHANGE</div>
                    <div class="metric-value">{estimated_return * 100:+.2f}%</div>
                    <div class="metric-change neutral">Historical average-return model</div>
                </div>
                """, unsafe_allow_html=True)

            # FORECAST VISUAL
            st.markdown(
                '<div class="section-heading">📈 Price projection</div>',
                unsafe_allow_html=True
            )

            forecast_chart = pd.DataFrame({
                "Historical Price": close.tail(60).reset_index(drop=True)
            })

            forecast_path = [
                latest * ((1 + average_daily_return) ** i)
                for i in range(1, forecast_days + 1)
            ]

            st.line_chart(forecast_chart, use_container_width=True)

            st.markdown("""
            <div class="panel">
                <div class="panel-title">Illustrative future scenarios</div>
                <div class="panel-subtitle">
                    A range derived from recent historical volatility,
                    not a guaranteed price target.
                </div>
            </div>
            """, unsafe_allow_html=True)

            scenario_cols = st.columns(3)

            with scenario_cols[0]:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-name">LOWER SCENARIO</div>
                    <div class="metric-value" style="color:#ff7185;">
                        ₹{lower_price:,.2f}
                    </div>
                </div>
                """, unsafe_allow_html=True)

            with scenario_cols[1]:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-name">MODEL ESTIMATE</div>
                    <div class="metric-value" style="color:#83b7ff;">
                        ₹{projected_price:,.2f}
                    </div>
                </div>
                """, unsafe_allow_html=True)

            with scenario_cols[2]:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-name">UPPER SCENARIO</div>
                    <div class="metric-value" style="color:#39d6a0;">
                        ₹{upper_price:,.2f}
                    </div>
                </div>
                """, unsafe_allow_html=True)

            # REASONS
            st.markdown(
                '<div class="section-heading">🧠 Why did the model reach this view?</div>',
                unsafe_allow_html=True
            )

            reasons = []

            if recent_momentum > 0:
                reasons.append(
                    f"Recent 20-session momentum is positive "
                    f"({recent_momentum * 100:.2f}%)."
                )
            elif recent_momentum < 0:
                reasons.append(
                    f"Recent 20-session momentum is negative "
                    f"({recent_momentum * 100:.2f}%)."
                )
            else:
                reasons.append("Recent momentum is approximately flat.")

            if average_daily_return > 0:
                reasons.append(
                    "The recent average daily return is positive."
                )
            elif average_daily_return < 0:
                reasons.append(
                    "The recent average daily return is negative."
                )
            else:
                reasons.append(
                    "The recent average daily return is close to zero."
                )

            if volatility > 0.025:
                reasons.append(
                    "Recent daily volatility is high, widening the scenario range."
                )
            else:
                reasons.append(
                    "Recent daily volatility is relatively lower than the model's high-volatility threshold."
                )

            st.markdown('<div class="panel">', unsafe_allow_html=True)

            for reason in reasons:
                st.markdown(f"• {reason}")

            st.markdown("</div>", unsafe_allow_html=True)

            # RISK NOTICE
            st.markdown("""
            <div class="panel">
                <div class="panel-title">⚠️ Forecast limitations</div>
                <div class="panel-subtitle" style="line-height:1.9;">
                    • This is a simple historical average-return model.<br>
                    • It does not use company financial statements or news.<br>
                    • The scenario range is not a statistical confidence interval.<br>
                    • Signal strength is not a calibrated probability.<br>
                    • The model can be wrong, especially during sudden market events.
                </div>
            </div>
            """, unsafe_allow_html=True)

            st.caption(
                "Source: Yahoo Finance historical prices. "
                "For educational research only, not investment advice."
            )

    else:
        st.info(
            "Choose a stock and forecast period, then click Generate Forecast."
        )

    if st.button("← Back to Dashboard"):
        st.session_state.active_page = "Dashboard"
        st.rerun()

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

                reviewed_articles = []
                seen_headlines = set()

                for article in articles:

                    headline = article.get("title", "Untitled article")
                    headline_lower = headline.lower()

                    source_info = article.get("source", {})
                    source_name = source_info.get(
                        "title", "Source not identified"
                    )

                    article_link = article.get("link", "")
                    domain = urlparse(article_link).netloc

                    flags = []

                    # Check for suspicious promotional or alarming language
                    for term in suspicious_terms:
                        if term in headline_lower:
                            flags.append(
                                f"Contains suspicious phrase: '{term}'"
                            )

                    # Check for repeated headlines
                    normalized_headline = " ".join(
                        headline_lower.split()
                    )

                    if normalized_headline in seen_headlines:
                        flags.append("Duplicate headline")

                    seen_headlines.add(normalized_headline)

                    # Check source information
                    if not domain:
                        flags.append("Source link is missing")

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

            elif not source_url.startswith(("https://", "http://")):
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

                st.session_state.evidence_records.append(record)

                st.success("Evidence record saved!")
                st.rerun()

        st.markdown("---")

        st.subheader("📂 Evidence Library")

        records = st.session_state.evidence_records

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

            if st.button(
                "🗑️ Clear Evidence Library",
                type="secondary"
            ):

                st.session_state.evidence_records = []

                st.success("Evidence library cleared.")
                st.rerun()

        st.markdown("---")

        st.caption(
            "Evidence records are currently stored in Streamlit session "
            "state. They may disappear when the app session restarts. "
            "The assessment is entered by the user and is not independently "
            "verified by this module."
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

                    st.success("Paper portfolio reset successfully.")

                    st.rerun()

                else:

                    st.error("Please confirm before resetting.")

        st.caption(
            "Educational simulation only. No real orders are placed. "
            "Market prices may be delayed. Portfolio data is stored "
            "in Streamlit session state and may reset when the session ends."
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

        col1, col2, col3 = st.columns(3)

        with col1:
            max_stock_exposure = st.number_input(
                "Maximum single-stock exposure (%)",
                min_value=5,
                max_value=100,
                value=20
            )

        with col2:
            max_sector_exposure = st.number_input(
                "Maximum sector exposure (%)",
                min_value=10,
                max_value=100,
                value=40
            )

        with col3:
            stress_loss = st.selectbox(
                "Stress test scenario",
                [-5, -10, -15, -20, -30],
                index=1,
                format_func=lambda x: f"{x}% market fall"
            )

        st.markdown("---")

        # Retrieve holdings and prices
        risk_rows = []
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
            "Sector limits are displayed as settings but are not enforced "
            "until sector classification is implemented."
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
<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:15px;">
    <div>
        <div class="mini-label">YOUR FINANCIAL COMMAND CENTRE</div>
        <div style="font-size:13px;color:#8294b3;margin-top:5px;">{now}</div>
    </div>
    <div style="background:#13233b;border:1px solid #2c4265;padding:9px 14px;border-radius:30px;color:#8dbaff;font-size:12px;">
        ✦ AI-POWERED RESEARCH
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
        Meet your AI-powered financial research desk. Explore companies,
        challenge market opinions, detect suspicious information and
        understand risk — all in one place.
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

        if cleaned_symbol:
            st.session_state.selected_stock = cleaned_symbol
        else:
            st.warning("Please enter a company or stock symbol.")

if st.session_state.selected_stock:
    st.success(
        f"Research request ready for {st.session_state.selected_stock}. "
        "The research engine will be connected in the next module."
    )

    if st.button("Open AI Research →"):
        st.session_state.active_page = "AI Research"
        st.rerun()

st.caption("Indian stocks: add .NS for NSE symbols, for example RELIANCE.NS. "
           "This search currently prepares a research request; it does not yet run the full analysis.")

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
        <div style="color:#c0cde2;font-size:13px;">Compare bullish, bearish and neutral arguments.</div>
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

        if new_watch and new_watch not in st.session_state.watchlist:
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

        if st.button("Explore →", key=f"feature_{feature[3]}", use_container_width=True):
            st.session_state.active_page = feature[3]
            st.rerun()

# FOOTER

st.markdown("""
<hr>
<div class="footer">
    <b>SIGNALDESK AI</b> &nbsp; | &nbsp; Intelligence over speculation.<br><br>
    For educational and research purposes only. Not investment advice.
    No real-money trading is supported.
</div>
""", unsafe_allow_html=True)

       
   


                
              
                           
