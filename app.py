
import streamlit as st
import pandas as pd
import yfinance as yf
import feedparser
from urllib.parse import quote
from datetime import datetime

# ---------------- PAGE SETUP ----------------

st.set_page_config(
    page_title="SignalDesk AI",
    page_icon="📊",
    layout="wide"
)

st.title("📊 SignalDesk AI")
st.caption("Autonomous Financial Research Desk | PromptWaves Hackathon 2026")

st.markdown("""
<style>
    .stApp {
        background-color: #0b1020;
    }
    [data-testid="stMetric"] {
        background: #151d30;
        padding: 16px;
        border-radius: 12px;
        border: 1px solid #27334d;
    }
</style>
""", unsafe_allow_html=True)


# ---------------- MARKET DATA ----------------

@st.cache_data(ttl=300)
def get_market_data(symbol):
    try:
        data = yf.download(
            symbol,
            period="1y",
            interval="1d",
            auto_adjust=True,
            progress=False,
            threads=False
        )

        if data.empty:
            return None

        # Handle different yfinance column formats
        close = data["Close"]

        if isinstance(close, pd.DataFrame):
            close = close.iloc[:, 0]

        result = pd.DataFrame({"Close": close}).dropna()

        if len(result) < 50:
            return None

        return result

    except Exception:
        return None


def research_agent(data):
    close = data["Close"]

    returns = close.pct_change().dropna()

    return {
        "price": float(close.iloc[-1]),
        "sma20": float(close.tail(20).mean()),
        "sma50": float(close.tail(50).mean()),
        "momentum": float(
            (close.iloc[-1] / close.iloc[-21] - 1) * 100
        ),
        "volatility": float(
            returns.tail(30).std() * (252 ** 0.5) * 100
        )
    }


# ---------------- NEWS RESEARCH ----------------

@st.cache_data(ttl=600)
def get_company_news(symbol):
    query = quote(symbol.replace(".NS", ""))
    url = (
        "https://news.google.com/rss/search?q="
        + query
        + "+stock+India&hl=en-IN&gl=IN&ceid=IN:en"
    )

    try:
        feed = feedparser.parse(url)
        articles = []

        for entry in feed.entries[:10]:
            articles.append({
                "title": entry.get("title", "Untitled"),
                "link": entry.get("link", ""),
                "published": entry.get("published", "Date unavailable")
            })

        return articles

    except Exception:
        return []


def sentiment_agent(articles):
    positive_words = [
        "growth", "profit", "surge", "strong", "gain",
        "record", "upgrade", "expansion", "rise"
    ]

    negative_words = [
        "loss", "fraud", "crash", "fall", "decline",
        "downgrade", "debt", "investigation", "risk"
    ]

    suspicious_words = [
        "guaranteed", "sure shot", "secret tip",
        "100% return", "insider information",
        "can't lose", "confirmed fraud"
    ]

    results = []

    for article in articles:
        title = article["title"].lower()

        positive = sum(word in title for word in positive_words)
        negative = sum(word in title for word in negative_words)

        if positive > negative:
            sentiment = "Positive"
        elif negative > positive:
            sentiment = "Negative"
        else:
            sentiment = "Neutral"

        suspicious = any(
            word in title for word in suspicious_words
        )

        results.append({
            **article,
            "sentiment": sentiment,
            "suspicious": suspicious
        })

    return results


# ---------------- THREE RESEARCH AGENTS ----------------

def debate_agents(research):

    price = research["price"]
    sma20 = research["sma20"]
    sma50 = research["sma50"]
    momentum = research["momentum"]

    bull_points = []
    bear_points = []
    neutral_points = []

    if price > sma20:
        bull_points.append("Price is above its 20-day average.")
    else:
        bear_points.append("Price is below its 20-day average.")

    if sma20 > sma50:
        bull_points.append("The 20-day trend is above the 50-day trend.")
    else:
        bear_points.append("The 20-day trend is below the 50-day trend.")

    if momentum > 0:
        bull_points.append("Recent 20-day momentum is positive.")
    else:
        bear_points.append("Recent 20-day momentum is negative.")

    if research["volatility"] > 35:
        neutral_points.append(
            "High historical volatility makes the trend less reliable."
        )
    else:
        neutral_points.append(
            "Historical volatility is not exceptionally high."
        )

    if not bull_points:
        bull_points.append("No strong positive technical signal was found.")

    if not bear_points:
        bear_points.append("No strong negative technical signal was found.")

    bull_score = len(bull_points)
    bear_score = len(bear_points)

    if bull_score > bear_score:
        verdict = "Bullish"
    elif bear_score > bull_score:
        verdict = "Bearish"
    else:
        verdict = "Mixed / Neutral"

    return {
        "Bull Agent": bull_points,
        "Bear Agent": bear_points,
        "Neutral Agent": neutral_points,
        "verdict": verdict
    }


# ---------------- FORECAST ----------------

def forecast_agent(research):

    score = 0

    if research["price"] > research["sma20"]:
        score += 1
    else:
        score -= 1

    if research["sma20"] > research["sma50"]:
        score += 1
    else:
        score -= 1

    if research["momentum"] > 0:
        score += 1
    else:
        score -= 1

    if score > 0:
        direction = "Positive / Upward"
    elif score < 0:
        direction = "Negative / Downward"
    else:
        direction = "Neutral"

    # Heuristic score, not a statistically calibrated probability
    probability = min(72.5, 50 + abs(score) * 7.5)

    return {
        "direction": direction,
        "probability": probability,
        "horizon": "4 weeks",
        "score": score
    }


# ---------------- RISK MANAGER ----------------

def risk_manager(data):

    returns = data["Close"].pct_change().dropna()

    volatility = float(
        returns.std() * (252 ** 0.5) * 100
    )

    cumulative = (1 + returns).cumprod()
    drawdown = cumulative / cumulative.cummax() - 1

    max_drawdown = abs(float(drawdown.min())) * 100

    risk_level = (
        "High" if volatility > 40 or max_drawdown > 25
        else "Moderate" if volatility > 20 or max_drawdown > 10
        else "Low"
    )

    return {
        "volatility": volatility,
        "drawdown": max_drawdown,
        "risk_level": risk_level
    }


# ---------------- PAPER PORTFOLIO ----------------

if "paper_cash" not in st.session_state:
    st.session_state.paper_cash = 100000.0

if "paper_initial" not in st.session_state:
    st.session_state.paper_initial = 100000.0

if "paper_positions" not in st.session_state:
    st.session_state.paper_positions = {}


# ---------------- DASHBOARD ----------------

st.sidebar.title("SignalDesk Navigation")
st.sidebar.info("Research • Debate • Forecast • Risk • Paper Trading")

symbol = st.text_input(
    "Enter NSE stock symbol",
    placeholder="Example: RELIANCE.NS or INFY.NS"
).strip().upper()

st.caption(
    "Live-data demonstration using Yahoo Finance and Google News RSS. "
    "Market data may be delayed or unavailable."
)

if st.button("🚀 Start Research", type="primary"):

    if not symbol:
        st.warning("Please enter a stock symbol.")

    else:
        with st.spinner("Research agents are working..."):

            data = get_market_data(symbol)

            if data is None:
                st.error(
                    "Market data could not be retrieved. "
                    "Check the symbol and try again."
                )

            else:
                research = research_agent(data)
                articles = get_company_news(symbol)
                news_results = sentiment_agent(articles)
                debate = debate_agents(research)
                forecast = forecast_agent(research)
                risk = risk_manager(data)

                st.session_state.last_symbol = symbol
                st.session_state.last_price = research["price"]
                st.session_state.last_research = research

                st.success("Research completed!")

                # MARKET OVERVIEW
                st.header("📈 Market Overview")

                c1, c2, c3, c4 = st.columns(4)

                c1.metric(
                    "Latest Price",
                    f"₹{research['price']:,.2f}"
                )

                c2.metric(
                    "20-Day Average",
                    f"₹{research['sma20']:,.2f}"
                )

                c3.metric(
                    "50-Day Average",
                    f"₹{research['sma50']:,.2f}"
                )

                c4.metric(
                    "20-Day Momentum",
                    f"{research['momentum']:.2f}%"
                )

                st.line_chart(data["Close"])

                st.markdown(
                    "[Market data source: Yahoo Finance]"
                    f"(https://finance.yahoo.com/quote/{symbol}/history/)"
                )

                # RESEARCH
                st.divider()
                st.header("🔍 Research Agent")

                st.write(
                    f"Annualised historical volatility: "
                    f"{research['volatility']:.2f}%"
                )

                st.write(
                    "The research agent studies price trends, "
                    "moving averages, momentum and historical volatility."
                )

                # DEBATE
                st.divider()
                st.header("⚖️ Multi-Agent Debate")

                for agent_name in [
                    "Bull Agent",
                    "Bear Agent",
                    "Neutral Agent"
                ]:
                    with st.expander(agent_name, expanded=True):
                        for point in debate[agent_name]:
                            st.write("• " + point)

                st.subheader("🧑‍⚖️ Judge Agent")
                st.write("Combined analytical view:", debate["verdict"])

                st.caption(
                    "The judge compares rule-based technical arguments. "
                    "It is not an independent human or AI investment analyst."
                )

                # FORECAST
                st.divider()
                st.header("🔮 Forecast Agent")

                f1, f2, f3 = st.columns(3)

                f1.metric("Directional View", forecast["direction"])
                f2.metric(
                    "Heuristic Probability",
                    f"{forecast['probability']:.1f}%"
                )
                f3.metric("Forecast Horizon", forecast["horizon"])

                st.warning(
                    "This probability is a simple technical-signal score, "
                    "not a calibrated prediction or a guarantee. "
                    "It must be tested against historical outcomes."
                )

                # NEWS
                st.divider()
                st.header("📰 News & Manipulation Monitor")

                if news_results:
                    for item in news_results:
                        st.markdown(
                            f"**{item['sentiment']}** — "
                            f"[{item['title']}]({item['link']})"
                        )

                        st.caption(
                            "Published: " + item["published"]
                        )

                        if item["suspicious"]:
                            st.error(
                                "Suspicious promotional or sensational wording. "
                                "Do not treat this story as verified."
                            )
                else:
                    st.info("No news articles were retrieved.")

                st.caption(
                    "Keyword flags are only preliminary screening. "
                    "They do not prove that a story is fake or manipulated."
                )

                # RISK
                st.divider()
                st.header("🛡️ Risk Manager")

                r1, r2, r3 = st.columns(3)

                r1.metric(
                    "Annualised Volatility",
                    f"{risk['volatility']:.2f}%"
                )

                r2.metric(
                    "Maximum Historical Drawdown",
                    f"{risk['drawdown']:.2f}%"
                )

                r3.metric("Risk Level", risk["risk_level"])

                st.subheader("Stress Test")

                st.write(
                    f"If the current price fell by 5%, "
                    f"the price would be approximately "
                    f"₹{research['price'] * 0.95:,.2f}."
                )

                st.write(
                    f"If the current price fell by 10%, "
                    f"the price would be approximately "
                    f"₹{research['price'] * 0.90:,.2f}."
                )

                # PAPER PORTFOLIO
                st.divider()
                st.header("💼 Paper Portfolio")

                st.write(
                    "Virtual starting capital: ₹1,00,000. "
                    "Maximum position size: 10% of starting capital."
                )

                st.metric(
                    "Virtual Cash",
                    f"₹{st.session_state.paper_cash:,.2f}"
                )

                st.subheader("Place a Virtual Trade")

                quantity = st.number_input(
                    "Number of shares",
                    min_value=1,
                    max_value=100000,
                    value=1,
                    step=1
                )

                trade_value = quantity * research["price"]
                current_holding = (
                    st.session_state.paper_positions.get(symbol, 0)
                )
                current_position_value = (
                    current_holding * research["price"]
                )
                max_position_value = (
                    st.session_state.paper_initial * 0.10
                )

                buy_col, sell_col = st.columns(2)

                with buy_col:
                    if st.button("🟢 Buy Virtually"):
                        if (
                            current_position_value + trade_value
                            > max_position_value
                        ):
                            st.error("This trade exceeds the 10% position limit.")
                        elif trade_value > st.session_state.paper_cash:
                            st.error("Not enough virtual cash.")
                        else:
                            st.session_state.paper_cash -= trade_value
                            st.session_state.paper_positions[symbol] = (
                                current_holding + quantity
                            )
                            st.success("Virtual purchase recorded.")
                            st.rerun()

                with sell_col:
                    if st.button("🔴 Sell Virtually"):
                        if quantity > current_holding:
                            st.error("You do not own enough virtual shares.")
                        else:
                            st.session_state.paper_cash += trade_value
                            st.session_state.paper_positions[symbol] = (
                                current_holding - quantity
                            )
                            st.success("Virtual sale recorded.")
                            st.rerun()

                st.subheader("Your Virtual Holdings")

                if st.session_state.paper_positions:
                    holdings = pd.DataFrame([
                        {"Symbol": key, "Shares": value}
                        for key, value
                        in st.session_state.paper_positions.items()
                        if value > 0
                    ])

                    if not holdings.empty:
                        st.dataframe(
                            holdings,
                            use_container_width=True
                        )
                    else:
                        st.info("No open virtual holdings.")
                else:
                    st.info("You have not made any virtual trades yet.")

                st.warning(
                    "Paper trading only. No real orders or brokerage "
                    "connections are supported."
                )

                # DISCLAIMER
                st.divider()

                st.warning(
                    "Educational research only. This application does not "
                    "provide investment advice or promise returns. "
                    "Forecasts are experimental and may be wrong."
                )


# ---------------- FOOTER ----------------

st.divider()

st.subheader("🤖 About SignalDesk AI")

st.write(
    "SignalDesk AI combines market research, independent analytical "
    "perspectives, forecasting, news screening and risk monitoring "
    "in one research workspace."
)

st.caption(
    "SignalDesk AI | PromptWaves Hackathon 2026 | "
    "Educational use only"
)

    
