
import streamlit as st

st.set_page_config(
    page_title="SignalDesk AI",
    page_icon="📊",
    layout="wide"
)

st.title("📊 SignalDesk AI")
st.subheader("Your Autonomous AI Financial Research Desk")

st.markdown("---")

st.info("Welcome! Analyse financial data, review AI research and understand investment risks.")

st.header("Research Dashboard")

company = st.text_input(
    "Enter Company Code",
    placeholder="Example: Company A17"
)

if st.button("Start Research"):
    if company:
        st.success(f"Research requested for {company}")
    else:
        st.warning("Please enter a company code.")

st.markdown("---")

st.header("Our AI Research Agents")

col1, col2 = st.columns(2)

with col1:
    st.subheader("🔍 Research Agent")
    st.write("Analyses company filings and financial information.")

    st.subheader("📈 Forecast Agent")
    st.write("Produces evidence-based forecasts.")

with col2:
    st.subheader("📰 News Agent")
    st.write("Checks news and suspicious market information.")

    st.subheader("⚖️ Risk Agent")
    st.write("Evaluates portfolio risks.")

st.caption("SignalDesk AI | Hackathon Project 2026")
