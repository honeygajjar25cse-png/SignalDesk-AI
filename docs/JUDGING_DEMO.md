# SignalDesk AI — 3-minute judging demo

## One-sentence pitch

SignalDesk AI is an evidence-first financial research workspace that brings market context, transparent forecasting, news-risk screening, source-linked reports and portfolio risk diagnostics into one workflow.

## Live demo sequence (3 minutes)

### 0:00–0:20 — The problem

Retail investors often see fragmented price charts, headlines and social claims. They need to distinguish observed facts, unverified headlines and their own assumptions before acting.

### 0:20–0:45 — Dataset Lab

1. Open **Dataset Lab** and explain that the competition CSV can be inspected for schema, missing values, duplicates and invalid prices.
2. Show the normalized CSV export. Explain that the official dataset is not silently substituted into forecasting until its schema and target are confirmed.

### 0:45–1:15 — AI Research


1. Open **AI Research** and enter `RELIANCE.NS` (or another ticker with available Yahoo Finance data).
2. Show the latest available close, daily change, moving averages, momentum and historical volatility.
3. Point out the market-data date and the original news links.
4. Download the **source-linked PDF research report**.
5. Explain that the report distinguishes market-derived metrics, headline metadata and saved human-reviewed evidence. It does not claim that a headline proves a story.

### 1:15–1:45 — News Verification

1. Open **News Verification** and scan the same company.
2. Show headline wording, near-duplicates, unique domains, top-domain share and the largest 24-hour publication cluster.
3. Explain that these are risk signals for a human investigator, not a verdict that a publisher or company manipulated the market.
4. Open one original article to demonstrate source traceability.

### 1:45–2:15 — Forecast and model accountability

1. Open **Forecast Centre** and run the available chronological backtest.
2. Show the test count, directional accuracy and Brier score beside the baseline.
3. Explain that a model is only useful if it is tested on later, unseen observations and compared with a simple benchmark.
4. Open **Forecast History** to show saved runs and CSV export.

### 2:15–2:40 — Risk and evidence

1. Open **Risk Manager** and explain volatility, drawdown and tail-risk estimates.
2. Open **Evidence Centre** and show how a claim, source URL, passage and human assessment can be recorded.

### 2:40–3:00 — Close

SignalDesk does not promise returns or automatically declare news true or false. Its differentiator is an auditable workflow: observe data, challenge claims, compare forecasts with a baseline, record evidence and understand risk.

## Claims to make accurately

- Market prices are obtained through Yahoo Finance via yfinance and may be delayed or incomplete.
- News items are discovered through Google News RSS; the current app does not independently verify the full article text.
- News-pattern flags are investigation prompts, not proof of coordinated manipulation.
- Without an API key, the debate uses transparent rule-based technical perspectives. With a configured OpenAI key, separate Bull, Bear and Neutral LLM calls are followed by an independent Judge call.
- AI-generated outputs are grounded only in the supplied metrics, headline metadata and user-entered evidence; they are not independent source verification.
- Forecast performance is historical and must not be described as a guaranteed future hit rate.
- The paper portfolio is a simulation, not a broker or live trading system.

## Before presenting

- Confirm the deployed app is running and the data provider is responding.
- Run the same demo ticker once before judging to warm up data requests.
- Check that a research PDF downloads and opens.
- If AI features are part of the demo, confirm Streamlit Secrets contains OPENAI_API_KEY and the API account has available billing/model access.
- Never display or share the secret key during the demo.
- Have one saved forecast and one evidence record ready if possible.
- Keep a backup screen recording in case external market/news feeds are temporarily unavailable.
- Do not invent competition-dataset results. Add the official dataset and scoring rubric only after confirming their permitted use and exact schema.
