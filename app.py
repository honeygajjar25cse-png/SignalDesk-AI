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




    
