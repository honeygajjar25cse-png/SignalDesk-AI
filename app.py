
import streamlit as st
import yfinance as yf
import pandas as pd
import feedparser
from urllib.parse import quote
from datetime import datetime

st.set_page_config(
    page_title="SignalDesk AI",
    page_icon="📊",
    layout="wide"
)

# ---------------- PAGE DESIGN ----------------

st.title("📊 SignalDesk AI")
st.subheader("Autonomous AI Financial Research Desk")

st.info(
    "Research Indian markets using live data, "
    "multiple analytical agents and risk assessment."
)

st.markdown("---")

# ---------------- MARKET DATA ----------------

@st.cache_data(ttl=300)
def get_market_data(symbol):
    ticker = yf.Ticker(symbol)
    data = ticker.history(period="6mo", interval="1d")

    if data.empty:
        return None

    return data


@st.cache_data(ttl=300)
def get_company_news(symbol):
    url = (
        "https://news.google.com/rss/search?q="
        + quote(symbol + " stock India")
        + "&hl=en-IN&gl=IN&ceid=IN:en"
    )

    feed = feedparser.parse(url)
    return feed.entries[:10]


# ---------------- RESEARCH AGENT ----------------

def research_agent(data):

    close = data["Close"]

    latest = float(close.iloc[-1])
    sma20 = float(close.tail(20).mean())
    sma50 = float(close.tail(50).mean())

    daily_return = close.pct_change().dropna()

    volatility = float(
        daily_return.tail(30).std() * (252 ** 0.5) * 100
    )

    return {
        "price": latest,
        "sma20": sma20,
        "sma50": sma50,
        "volatility": volatility
    }


# ---------------- NEWS / SENTIMENT AGENT ----------------

def sentiment_agent(news):

    positive_words = [
        "growth", "profit", "strong", "surge",
        "upgrade", "record", "expansion"
    ]

    negative_words = [
        "loss", "fraud", "crash", "decline",
        "downgrade", "debt", "fall", "investigation"
    ]

    suspicious_words = [
        "guaranteed", "insider tip", "double money",
        "unverified", "rumour", "urgent buy"
    ]

    results = []

    for item in news:
        title = item.get("title", "")
        text = title.lower()

        positive = sum(word in text for word in positive_words)
        negative = sum(word in text for word in negative_words)

        suspicious = any(
            word in text for word in suspicious_words
        )

        results.append({
            "title": title,
            "link": item.get("link", ""),
            "sentiment": (
                "Positive" if positive > negative
                else "Negative" if negative > positive
                else "Neutral"
            ),
            "suspicious": suspicious
        })

    return results


# ---------------- THREE DEBATE AGENTS ----------------

def debate_agents(research):

    price = research["price"]
    sma20 = research["sma20"]
    sma50 = research["sma50"]
    volatility = research["volatility"]

    # Agent 1: Momentum analyst
    if price > sma20 and sma20 > sma50:
        momentum = "Bullish"
        momentum_reason = "Price and moving averages show positive momentum."
    elif price < sma20 and sma20 < sma50:
        momentum = "Bearish"
        momentum_reason = "Price and moving averages show negative momentum."
    else:
        momentum = "Neutral"
        momentum_reason = "Moving averages show mixed signals."

    # Agent 2: Trend analyst
    if price > sma50:
        trend = "Bullish"
        trend_reason = "Price is above its 50-day average."
    else:
        trend = "Bearish"
        trend_reason = "Price is below its 50-day average."

    # Agent 3: Risk analyst
    if volatility < 20:
        risk = "Bullish"
        risk_reason = "Historical volatility is relatively low."
    elif volatility > 40:
        risk = "Bearish"
        risk_reason = "Historical volatility is elevated."
    else:
        risk = "Neutral"
        risk_reason = "Historical volatility is moderate."

    opinions = [momentum, trend, risk]

    bullish = opinions.count("Bullish")
    bearish = opinions.count("Bearish")

    if bullish > bearish:
        verdict = "Bullish"
    elif bearish > bullish:
        verdict = "Bearish"
    else:
        verdict = "Neutral"

    # Heuristic agreement score, not a validated probability
    confidence = round(
        50 + abs(bullish - bearish) * 15
    )

    return {
        "Momentum Agent": (momentum, momentum_reason),
        "Trend Agent": (trend, trend_reason),
        "Risk Agent": (risk, risk_reason),
        "verdict": verdict,
        "confidence": confidence
    }


# ---------------- RISK MANAGER ----------------

def risk_manager(data):

    returns = data["Close"].pct_change().dropna()

    volatility = returns.std() * (252 ** 0.5)

    cumulative = (1 + returns).cumprod()
    drawdown = cumulative / cumulative.cummax() - 1

    max_drawdown = abs(float(drawdown.min())) * 100

    risk_level = (
        "High" if volatility > 0.40 or max_drawdown > 25
        else "Moderate" if volatility > 0.20
        else "Low"
    )

    return {
        "volatility": volatility * 100,
        "drawdown": max_drawdown,
        "risk_level": risk_level
    }


# ---------------- DASHBOARD ----------------

st.header("🔎 Research Dashboard")

symbol = st.text_input(
    "Enter NSE Stock Symbol",
    placeholder="Example: RELIANCE.NS or INFY.NS"
).strip().upper()

st.caption(
    "Enter a Yahoo Finance-compatible symbol. "
    "This live-data demo does not map anonymised company codes."
)

if st.button("🚀 Start Research", type="primary"):

    if not symbol:
        st.warning("Please enter a stock symbol.")

    else:
        with st.spinner("Research agents are analysing market data..."):

            try:
                data = get_market_data(symbol)

                if data is None:
                    st.error(
                        "No market data found. Check your stock symbol."
                    )

                else:
                    research = research_agent(data)
                    news = get_company_news(symbol)
                    sentiment = sentiment_agent(news)
                    debate = debate_agents(research)
                    risk = risk_manager(data)

                    st.success("Research completed!")

                    # Market overview
                    st.header("📈 Live Market Overview")

                    col1, col2, col3 = st.columns(3)

                    col1.metric(
                        "Latest Price",
                        f"₹{research['price']:.2f}"
                    )

                    col2.metric(
                        "20-Day Average",
                        f"₹{research['sma20']:.2f}"
                    )

                    col3.metric(
                        "50-Day Average",
                        f"₹{research['sma50']:.2f}"
                    )

                    st.caption(
                        "Historical market data: Yahoo Finance. "
                        "Latest available price may be delayed."
                    )

                    # Price chart
                    st.subheader("Price History")
                    st.line_chart(data["Close"])

                    # Research agent
                    st.markdown("---")
                    st.header("🔍 Research Agent")

                    st.write(
                        f"30-day annualised historical volatility: "
                        f"{research['volatility']:.2f}%"
                    )

                    # News
                    st.markdown("---")
                    st.header("📰 News & Sentiment Agent")

                    if sentiment:

                        for item in sentiment:

                            st.markdown(
                                f"**{item['sentiment']}** — "
                                f"[{item['title']}]({item['link']})"
                            )

                            if item["suspicious"]:
                                st.warning(
                                    "Potentially suspicious wording. "
                                    "Verify independently before relying on this story."
                                )

                    else:
                        st.warning("No recent news articles were found.")

                    # Debate
                    st.markdown("---")
                    st.header("⚖️ Multi-Agent Debate")

                    for agent, opinion in debate.items():

                        if agent not in [
                            "verdict", "confidence"
                        ]:
                            st.subheader(agent)
                            st.write("View:", opinion[0])
                            st.write("Reason:", opinion[1])

                    st.subheader("🧑‍⚖️ Judge Agent")

                    st.write(
                        "Combined analytical view:",
                        debate["verdict"]
                    )

                    st.write(
                        "Agent agreement score:",
                        f"{debate['confidence']}%"
                    )

                    st.caption(
                        "This is a rule-based agreement score, "
                        "not a calibrated probability of future returns."
                    )

                    # Risk
                    st.markdown("---")
                    st.header("🛡️ Risk Manager")

                    r1, r2, r3 = st.columns(3)

                    r1.metric(
                        "Annualised Volatility",
                        f"{risk['volatility']:.2f}%"
                    )

                    r2.metric(
                        "Maximum Drawdown",
                        f"{risk['drawdown']:.2f}%"
                    )

                    r3.metric(
                        "Risk Level",
                        risk["risk_level"]
                    )

                    # Paper portfolio
                    st.markdown("---")
                    st.header("💼 Paper Portfolio")

                    capital = st.number_input(
                        "Virtual Portfolio Capital (₹)",
                        min_value=1000,
                        value=100000,
                        step=1000
                    )

                    allocation = capital * 0.10

                    st.metric(
                        "Maximum Illustrative Position",
                        f"₹{allocation:,.2f}"
                    )

                    st.caption(
                        "Illustrative 10% position limit. "
                        "No real orders or brokerage connections."
                    )

                    # Disclaimer
                    st.markdown("---")

                    st.warning(
                        "Educational research only. "
                        "Signals are heuristic and not validated forecasts. "
                        "News keyword analysis can produce false positives. "
                        "This application does not provide investment advice."
                    )

            except Exception as e:
                st.error(f"Research error: {e}")

# ---------------- AGENTS ----------------

st.markdown("---")
st.header("🤖 Our AI Research Agents")

col1, col2 = st.columns(2)

with col1:
    st.subheader("🔍 Research Agent")
    st.write("Studies historical market prices and trends.")

    st.subheader("📈 Forecast Agent")
    st.write("Combines analytical signals into a directional view.")

    st.subheader("⚖️ Debate Agent")
    st.write("Compares three independent analytical perspectives.")

with col2:
    st.subheader("📰 News Agent")
    st.write("Collects news and analyses headline sentiment.")

    st.subheader("🛡️ Risk Agent")
    st.write("Measures volatility and historical drawdown.")

    st.subheader("🧑‍⚖️ Judge Agent")
    st.write("Combines agent opinions into a research conclusion.")

st.caption(
    "SignalDesk AI | PromptWaves Hackathon 2026"
)




    
