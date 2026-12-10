# SignalDesk AI — Competition demo runbook

## Before recording or judging

1. Use the official PromptWaves dataset only. Do not use Yahoo Finance, public market feeds or real company identities in competition mode.
2. Confirm the official benchmark definition. The current engine uses an equal-weighted anonymised-company proxy until the organiser index schema is mapped.
3. Prepare the official anonymised price CSV with date, company code and close columns.
4. Prepare source-document CSV with document_id, title, content, and ideally source metadata.
5. Prepare feed CSV with title, source, and any available timestamp/content fields.
6. Configure OPENAI_API_KEY in Streamlit Secrets if showing the LLM debate. API billing is separate. Never show the key.
7. Confirm CI is green and the deployed app opens in Competition Desk mode.

## 3-minute walkthrough

### 0:00–0:25 — Problem and guardrails
Explain that SignalDesk works on the organiser's anonymised frozen market. It does not attempt to identify companies or fetch external market facts.

### 0:25–0:55 — Dataset and forecast
Upload the official price CSV, confirm the schema, show validation counts and run the 20-session relative-performance forecast. Show Brier, base-rate Brier, Brier skill, sample count and reliability bins. Explain that lower Brier is better and that the current benchmark is a proxy until the organiser index is mapped.

### 0:55–1:25 — Source-grounded research
Upload the source-document export. Enter one factual claim and exact excerpt. Show that the checker verifies document ID and exact passage presence, not semantic truth. Explain that unsupported claims must remain labelled unverified.

### 1:25–1:55 — Manipulation resistance
Upload the official news/social feed. Show duplicate, source concentration, publication burst and prompt-injection flags. Explain that these are investigation signals, not proof that a story is false.

### 1:55–2:20 — Live Market Shock
Add a judge-supplied feed item, then show the feed re-screening immediately. For a poisoned document, explain that instruction-like text is quarantined as untrusted data and never treated as an instruction.

### 2:20–2:45 — Debate and portfolio
Run Bull, Bear, Neutral and Judge roles. If the API key is absent, explicitly label the local fallback as deterministic and price-only. Show paper allocation limits, historical Sharpe/drawdown and a stress scenario. Confirm no real order is sent.

### 2:45–3:00 — Close
SignalDesk separates observed data, model estimates, exact source passages and uncertainty. It does not promise returns or claim to prove manipulation automatically.

## Claims to avoid

- Do not call the equal-weighted proxy the official index.
- Do not call an exact quote match proof that the claim is true.
- Do not call a heuristic flag proof of misinformation or coordination.
- Do not claim a probability is calibrated unless reliability results support it.
- Do not claim LLM agents ran when the deterministic fallback was used.
- Do not claim a full portfolio backtest from static current weights.
- Do not imply any real-money trade was placed.
