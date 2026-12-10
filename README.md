# SignalDesk AI

**An evidence-first financial research workspace for Indian retail-market research.**

SignalDesk brings market context, optional LLM-assisted research and multi-agent debate, dataset quality inspection, chronological forecasting experiments, news-claim triage, a claim-and-source library, paper trading and portfolio risk diagnostics into one Streamlit application.

> **Important:** SignalDesk is an educational research prototype, not investment advice, a broker, or a market-manipulation detector. Historical performance does not guarantee future results. News screening flags patterns for human review; it does not decide whether an article or claim is true.

## Product modules

| Module | What it does |
|---|---|
| Dashboard | Market pulse, watchlist and research shortcuts |
| Dataset Lab | CSV schema profiling, missing-value and duplicate checks, price-series validation and normalized CSV export |
| AI Research | Company/market research view, optional source-bounded AI brief, source links and downloadable PDF report |
| Agent Debate | Rule-based technical scorecard plus optional independent OpenAI Bull, Bear, Neutral and Judge agents |
| News Verification | Heuristic headline screening plus optional AI claim triage against saved evidence |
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

## Optional OpenAI integration

AI Research, AI-assisted news claim triage and the four-role Agent Debate can use the OpenAI Responses API. The API key is optional: without it, the deterministic research tools and rule-based debate remain available.

For local development, create `.streamlit/secrets.toml` (this file is ignored by Git) with:

```toml
OPENAI_API_KEY = "your-secret-key"
```

For Streamlit Community Cloud, open the app's **Settings → Secrets** and add the same TOML entry. Never commit the key, put it in source code, or paste it into an issue or chat. API usage is billed separately by the API provider. Set `SIGNALDESK_OPENAI_MODEL` to select an account-enabled model; the default is `gpt-6.2-astra`.

The LLM receives only compact market metrics, RSS headline metadata and saved evidence excerpts supplied by the app. Headlines are not treated as verified article text, and saved evidence remains user-entered until independently checked. Agent outputs are interpretations, not facts or investment recommendations.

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
python -m compileall -q .
```

GitHub Actions runs these checks for pushes to the main/feature branches and pull requests.

## Remaining competition-critical work

1. Upload the official competition dataset in Dataset Lab and confirm its schema, target definition, permitted use and judging rubric before using it for evaluation.
2. Add outcome-maturity tracking so saved forecasts can be scored after their horizon completes.
3. Add article-body and primary-source retrieval before claiming that news content has been independently verified.
4. Add a managed database and per-user authentication/isolation before multi-user public deployment.
5. Validate the app against the official competition evaluator; unit tests are not a substitute for a judging score.
6. Use the judging demo guide in `docs/JUDGING_DEMO.md` for a repeatable walkthrough.

## Responsible-use principles

- Never present a headline flag as a verified falsehood.
- Show the benchmark beside model performance.
- Disclose missing, stale or insufficient data.
- Do not imply that a directional probability is a guaranteed return.
- Paper trades only; no real-money order execution.