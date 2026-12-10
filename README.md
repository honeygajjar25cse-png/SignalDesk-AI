# SignalDesk AI

**An evidence-first financial research workspace for Indian retail-market research.**

SignalDesk brings market context, explainable technical analysis, chronological forecasting experiments, headline screening, a claim-and-source library, paper trading and portfolio risk diagnostics into one Streamlit application.

> **Important:** SignalDesk is an educational research prototype, not investment advice, a broker, or a market-manipulation detector. Historical performance does not guarantee future results. News screening flags patterns for human review; it does not decide whether an article or claim is true.

## Product modules

| Module | What it does |
|---|---|
| Dashboard | Market pulse, watchlist and research shortcuts |
| AI Research | Company/market research view with price context, source links and downloadable source-linked PDF report |
| Agent Debate | Explainable bullish, bearish, neutral and judge-style technical perspectives |
| Forecast Centre | Logistic direction model with chronological walk-forward validation |
| News Verification | Screens promotional wording, near-duplicate headlines, stale coverage, publisher-domain concentration and publication-time bursts |
| Evidence Centre | Stores claims, source URLs, excerpts and human-entered assessments |
| Paper Portfolio | Virtual buy/sell workflow with no real orders |
| Risk Manager | Exposure, historical volatility, drawdown, VaR-style and correlation diagnostics |
| Forecast History | Saved model runs, filters and CSV export |

## Run locally

Requires Python 3.10 or newer.

```bash
git clone https://github.com/honeygajjar25cse-png/SignalDesk-AI.git
cd SignalDesk-AI
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Windows PowerShell activation: `.venv\\Scripts\\Activate.ps1`.

## Data sources and methodology

- **Market prices:** Yahoo Finance through `yfinance`. Quotes may be delayed, incomplete or unavailable.
- **Headlines:** Google News RSS via `feedparser`. Headlines and publisher metadata are not proof of a claim.
- **Forecasting:** A regularized logistic direction model using 5/20/60-session momentum, rolling volatility and a moving-average gap. Historical tests are chronological and only train on outcomes matured before each test date.
- **Risk:** Historical return calculations are descriptive. Portfolio risk uses overlapping daily returns and current-value weights as an approximation, not a reconstruction of past cash flows.

## Storage

Forecast runs, evidence records and the paper-trading portfolio are stored in SQLite at `signaldesk_data.db` by default. Set `SIGNALDESK_DB_PATH` to choose another location. SQLite storage survives ordinary app reruns and browser sessions while the underlying filesystem remains available. The current prototype uses one shared local database; do not expose it to multiple unrelated users or store private information until authentication and per-user data isolation are implemented.

**Hosting note:** Some hosted app environments use ephemeral filesystems. For guaranteed long-term persistence, attach a persistent disk or connect a managed database before relying on the evidence library or forecast archive.

## Quality checks

```bash
python -m unittest discover -s tests -v
python -m compileall -q app.py signaldesk_engine.py
```

GitHub Actions runs these checks for pushes to the main/feature branches and pull requests.

## Current limitations / next integration steps

1. Connect the official competition dataset once its file, schema, scoring rubric and permitted-use rules are available. The app must not substitute synthetic data for the official evaluation dataset.
2. Add outcome-maturity tracking so saved forecasts can be scored after their horizon completes.
3. Add optional LLM-assisted evidence synthesis only with a configured provider key, citations and explicit source-grounding checks. The current debate module is transparent and rule-based.
4. Expand the PDF research report after article-text retrieval and primary-source connectors are added; current news entries are headline metadata only.
5. Use the judging demo guide in `docs/JUDGING_DEMO.md` for a repeatable three-minute walkthrough.
4. Use a persistent managed database for multi-user hosted deployments.
5. Add source-level reputation/ownership data only from a documented, maintainable provider.

## Responsible-use principles

- Never present a headline flag as a verified falsehood.
- Show the benchmark beside model performance.
- Disclose missing, stale or insufficient data.
- Do not imply that a directional probability is a guaranteed return.
- Paper trades only; no real-money order execution.