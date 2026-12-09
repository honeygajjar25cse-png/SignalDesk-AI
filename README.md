# SignalDesk AI

**Evidence-first financial research desk — hackathon prototype**

SignalDesk AI brings market research, claim screening, evidence review, historical forecasting and paper-portfolio risk monitoring into one Streamlit workspace.

Its core principle is simple:

> A financial claim should be traceable to evidence, challenged before it is trusted, and separated from a model's forecast.

## Product workflow

```mermaid
flowchart TD
    A[Market data and submitted claims] --> B[Research Room]
    A --> C[News Verification]
    C --> D[Intelligence Trace]
    D --> E[Evidence Centre]
    B --> F[Agent Debate]
    E --> F
    F --> G[Human-reviewed thesis]
    B --> H[Forecast Centre]
    H --> I[Forecast History]
    G --> J[Paper Portfolio]
    H --> J
    J --> K[Risk Manager]
```

## Current modules

| Module | What it does | Important limitation |
|---|---|---|
| Dashboard | Market overview, watchlist and workspace navigation | Market quotes may be delayed or unavailable |
| AI Research | Price history, technical indicators and news headlines | Not a full fundamental valuation; news is not independently verified |
| Agent Debate | Rule-based Bull, Bear, Neutral and Judge perspectives | These are deterministic rules, not independent LLM agents |
| Forecast Centre | NumPy logistic model with chronological walk-forward testing | Experimental historical model; probability may be poorly calibrated |
| Forecast History | Logs forecast runs and checks whether a forecast horizon has matured, then scores its realized direction with Brier score and hit rate | Session-scoped; outcome checks depend on later Yahoo Finance prices and are not proof of predictive skill |
| Intelligence Trace | Accepts user-submitted claims and screens wording, missing source fields, duplicate text and instruction-like content | Screening is not fact-checking and does not fetch source pages |
| News Verification | Screens Google News RSS headlines for selected warning signals | Does not authenticate publishers or verify article contents |
| Evidence Centre | Stores source titles, URLs, passages and human-entered assessments | Records are session-scoped and assessments are user-entered |
| Paper Portfolio | Simulated cash, holdings, trades and P/L with a configurable single-stock limit enforced at buy time | No real orders; state may reset with the session |
| Risk Manager | Exposure, volatility, a static-current-weight Sharpe/drawdown proxy and stress scenarios | Not a transaction-level account history; sector classification is not connected |

## A 90-second judge walkthrough

1. Open **AI Research** and enter a ticker such as `RELIANCE.NS`.
2. Open **Intelligence Trace** and submit a clearly sourced claim with its exact passage.
3. Inspect the screening flags; explain that a flag is a review prompt, not a truth verdict.
4. Open **Evidence Centre** and review the passage. Keep it marked **Not reviewed** until a human assesses it.
5. Open **Agent Debate** and show how the same evidence context is displayed beside the rule-based Bull, Bear, Neutral and Judge perspectives.
6. Open **Forecast Centre** to show the chronological walk-forward evaluation and benchmark comparison.
7. Open **Paper Portfolio** and **Risk Manager** to demonstrate virtual-only trading, concentration checks and stress scenarios.

For the demo, use a real source that you have opened and checked yourself. Do not invent a citation or describe the deterministic debate as independent AI agents.

## Evidence and safety principles

- Screening flags are review prompts, not verdicts of truth or falsehood.
- A missing flag does not mean a claim is true.
- Source URL checks validate URL format only; the app does not fetch or authenticate a destination.
- Text copied from a source is treated as untrusted data. Instruction-like text inside a document must never override application instructions.
- Human-entered evidence assessments are clearly distinguished from independently verified facts.
- Forecast probabilities are model outputs, not guarantees.
- Paper trading only. No broker connection or real-money orders.
- Educational research only; this is not investment advice.

## Data sources

- Historical market prices: Yahoo Finance through `yfinance`.
- News headlines: Google News RSS through `feedparser`.
- User-submitted source links and excerpts: supplied by the person using the app.

Market data and news availability depend on third-party providers. Check the applicable hackathon rules before enabling or presenting any external data source.

## Run locally

1. Install Python 3.10 or newer.
2. Clone the repository.
3. Create and activate a virtual environment (recommended).
4. Install dependencies.
5. Start Streamlit.

```bash
git clone https://github.com/honeygajjar25cse-png/SignalDesk-AI.git
cd SignalDesk-AI
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

On Windows, activate the environment with:

```powershell
.venv\Scripts\Activate.ps1
```

## Run the tests

The evidence screening helpers have standard-library unit tests:

```bash
python -m unittest discover -s tests -v
```

## Deployment

The app is designed for Streamlit Community Cloud. Set the repository to this project and the main file to `app.py`. The repository root must include `requirements.txt`.

## Current engineering status

This is an evolving hackathon prototype, not a production financial product. The app currently uses Streamlit session state for user-created records, so data is not durable across all sessions or restarts. Before production use, add authentication, durable database storage, audit logging, secrets management, rate limiting, monitoring, stronger data validation and independent security review.

See [docs/PRODUCT_BLUEPRINT.md](docs/PRODUCT_BLUEPRINT.md) for the product architecture, implementation backlog, judging strategy and demo plan.
