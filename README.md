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
| Agent Debate | Deterministic technical baseline plus optional Gemini Bull, Bear, Skeptic and Judge role calls | Gemini calls use one configured model in separate prompts; not independent models, and AI probabilities are not calibrated |
| Forecast Centre | NumPy logistic model with chronological walk-forward testing, baseline Brier comparison and reliability-bin calibration diagnostics | Experimental historical model; probability may be poorly calibrated |
| Forecast History | Logs forecast runs and checks whether a forecast horizon has matured, then scores its realized direction with Brier score and hit rate | Session-scoped; outcome checks depend on later Yahoo Finance prices and are not proof of predictive skill |
| Intelligence Trace | Accepts user-submitted claims and screens wording, missing source fields, duplicate text and broader instruction-like content | Screening is not fact-checking and does not fetch source pages |
| News Verification | Screens Google News RSS headlines for alarming language, near-duplicate headlines across distinct domains and source concentration | Pattern signals can reflect syndication; the app does not authenticate publishers, verify article contents or prove coordination |
| Evidence Centre | Stores source titles, URLs, passages and human-entered assessments in a workspace-scoped SQLite store | Records are not independently authenticated; hosted local storage may reset when the app container is rebuilt |
| Paper Portfolio | Simulated cash, holdings, trades and P/L with configurable single-stock and manually classified sector limits enforced at buy time; sell quantities are validated before balances change | No real orders; sector labels are user-entered; hosted local storage may reset on container rebuild |
| Risk Manager | Stock and sector exposure, volatility, a static-current-weight Sharpe/drawdown proxy and stress scenarios | Not a transaction-level account history; sector labels are manually selected and not independently verified |

## Accessibility and usability

The interface uses separate contrast palettes for the dark research canvas/sidebar and the light cards, alerts, charts and tables. It includes visible keyboard focus states, visible labels for interactive controls, semantic section headings and underlined links. Interactive controls use larger minimum target heights, chart sections include nearby text descriptions, and reduced-motion preferences are respected. A static accessibility contract test runs in CI to catch missing or collapsed widget labels and missing chart descriptions. These are practical accessibility improvements, not a claim of full WCAG conformance; a manual screen-reader and browser audit is still required.

## Performance

Market-history, market-quote batches and Google News RSS requests are cached for five minutes to reduce repeated downloads. User-entered ticker strings are normalized and checked against a strict exchange-symbol character set before they reach the market-data provider. Submitted claims are limited to 500 characters, source titles to 200 and evidence passages to 5,000 to bound storage and model context. The dashboard deduplicates index and watchlist symbols, caps one quote batch at 25 symbols and limits user watchlists to 20 entries, then loads quote results concurrently with a fixed maximum of four workers instead of waiting for each symbol serially. The walk-forward forecast result is cached for one hour for an identical price-history input and horizon, avoiding repeated model fitting during ordinary Streamlit reruns. RSS requests have an eight-second network timeout, read at most 1 MB per response, and return a bounded, normalized set of headlines. Walk-forward forecast evaluation uses a precomputed position lookup, binary-search-based matured-label windows instead of rebuilding a full training mask on every prediction, and reuses the already-built feature matrix for the latest prediction. The interface uses a system font stack rather than blocking on a third-party font download. The Bull, Bear and Skeptic Gemini requests run concurrently with a fixed three-worker limit; the Judge runs after those perspectives complete. Cache lifetimes are freshness/performance trade-offs; market data may remain cached for up to five minutes and forecast results for up to one hour for identical inputs.

## PromptWaves requirement traceability

The dashboard includes a **PromptWaves requirement coverage** expander that maps the eight judging requirements to the relevant workspace and states the current limitations. Treat the status as a transparent implementation map, not a claim of full compliance:

- Research: price history, technical indicators, headlines and user-submitted evidence.
- Debates: Bull, Bear, Skeptic and Judge perspectives; one configured model is used for the optional LLM role calls.
- Forecasts: directional probabilities, chronological walk-forward evaluation, baseline comparison, reliability-bin ECE diagnostics and matured-outcome scoring; calibration remains unproven.
- Citations: source titles, URLs, passages and record IDs are retained; AI citations are restricted to supplied context records, but source authenticity is not independently established.
- Manipulation resistance: language, duplicate, headline-pattern, unsafe-URL-shape and prompt-injection screening; flags are not verdicts.
- Risk: virtual-only paper trading, buy concentration checks, validated sell quantities and illustrative stress scenarios; sector classification is manual.
- Explainability: plain-language context, chart descriptions, forecast metrics and visible limitations; no voice or regional-language mode yet.
- Guardrails: educational-use disclosures and no real-money order execution.

Use the expander during a demo to show both implemented behavior and remaining gaps. Do not describe partial capabilities as completed verification.

## A 90-second judge walkthrough

1. Open **AI Research** and enter a ticker such as `RELIANCE.NS`.
2. Open **Intelligence Trace** and submit a clearly sourced claim with its exact passage.
3. Scan the news feed and show how near-duplicate headlines across different domains and source concentration are flagged. Explain that syndication can cause repetition, so a pattern is a review prompt—not proof of manipulation or falsehood.
4. Open **Evidence Centre** and review the passage. Keep it marked **Not reviewed** until a human assesses it.
5. Open **Agent Debate** and show how the same evidence context is displayed beside the rule-based Bull, Bear, Neutral and Judge perspectives.
6. Open **Forecast Centre** to show the chronological walk-forward evaluation and benchmark comparison.
7. Open **Paper Portfolio** and **Risk Manager** to demonstrate virtual-only trading, concentration checks and stress scenarios.

For the demo, use a real source that you have opened and checked yourself. Do not invent a citation or describe the deterministic debate as independent AI agents.

## Optional Gemini AI debate

The Agent Debate page includes an optional four-role LLM workflow: Bull, Bear, Skeptic and Judge. It makes four separate calls to the same configured Gemini model. It is not four independent models, and the model's subjective probability is not a calibrated forecast.

To enable it, add these values in **Streamlit Community Cloud → App settings → Secrets** (never commit an API key to GitHub):

```toml
GEMINI_API_KEY = "your-own-api-key"
GEMINI_MODEL = "gemini-2.5-flash"
```

Without a key, the deterministic technical debate remains available. The AI workflow bounds supplied evidence, treats source passages as untrusted data, limits response size, and only displays citation IDs that were present in the exact evidence records sent to the model.

## Workspace storage

The app uses a small SQLite database to save evidence, claim records, forecast history, watchlist and paper-portfolio state for the active Streamlit workspace. This supports persistence across normal reruns in that workspace. It is not a user-account database or a managed cloud database; a new browser workspace is isolated, and Streamlit Community Cloud may reset local files when its container is rebuilt. Use managed database storage before production use.

## Evidence and safety principles

- Screening flags are review prompts, not verdicts of truth or falsehood.
- A missing flag does not mean a claim is true.
- Similar headlines across domains may be syndication or shared-release coverage; they are not automatically independent corroboration or proof of coordinated manipulation.
- Source URL checks reject malformed URLs, embedded credentials, local/internal hostnames and non-public IP destinations. These are syntax/destination-shape checks only; the app does not fetch or authenticate a destination.
- Text copied from a source is treated as untrusted data. Multiple instruction-like patterns are flagged for review, and such text must never override application instructions.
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

Evidence screening and public-URL validation, Gemini citation provenance, market-symbol validation, forecast calibration/leakage helpers, SQLite workspace isolation, paper buy/sell risk rules, accessibility contrast contracts and security input handling have automated tests:

```bash
python -m unittest discover -s tests -v
```

GitHub Actions also runs Ruff checks across the repository, compiles the Python files and measures branch coverage for the isolated core modules. The current verified branch-coverage report is 91% across 114 unit tests; CI enforces a minimum of 85% for those core modules. This coverage figure excludes the Streamlit page-rendering layer and is not a substitute for browser-level integration testing.

## Deployment

The app is designed for Streamlit Community Cloud. Set the repository to this project and the main file to `app.py`. The repository root must include `requirements.txt`.

## Current engineering status

This is an evolving hackathon prototype, not a production financial product. The app uses workspace-scoped SQLite on the local app filesystem for user-created records. This is not guaranteed durable across hosted container rebuilds or separate browser workspaces. Before production use, add authentication, durable database storage, audit logging, secrets management, rate limiting, monitoring, stronger data validation and independent security review.

See [docs/PRODUCT_BLUEPRINT.md](docs/PRODUCT_BLUEPRINT.md) for the product architecture, implementation backlog, judging strategy and demo plan. See [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) for the judge walkthrough and [docs/FINAL_QA_CHECKLIST.md](docs/FINAL_QA_CHECKLIST.md) for the deployment and recording checklist.
