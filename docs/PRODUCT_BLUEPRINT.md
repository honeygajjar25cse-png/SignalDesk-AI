# SignalDesk AI — Product and Developer Blueprint

## 1. Product thesis

**SignalDesk AI is an evidence-first financial research workflow.**

The product should not claim to know the future or to replace a qualified financial professional. It should help a researcher answer five questions:

1. What is being claimed?
2. Where did the information come from?
3. What evidence supports or challenges it?
4. What does the available market data suggest, and how uncertain is that estimate?
5. What could go wrong if a paper portfolio acted on the thesis?

The product's differentiator is not the number of dashboard pages. It is the traceable path from source material to a cautious, reviewable decision.

## 2. Winning-hackathon product experience

A strong live demo should tell one coherent story rather than tour every page.

### The demo scenario

A judge submits a dramatic financial headline about a listed company.

SignalDesk should:

1. Capture the exact claim, ticker, publisher, URL and quoted passage.
2. Screen the text for urgency, promotional language, duplicates, missing source details and instruction-like text.
3. Show the reason behind each screening flag.
4. Add the submitted passage to the Evidence Centre as **Not reviewed**.
5. Let a human reviewer classify the passage as supporting, partially supporting, contradicting or insufficient.
6. Show the same evidence records beside the Research Room and Agent Debate.
7. Keep the quantitative price forecast separate from human-entered evidence, explaining that the model has not consumed that evidence.
8. Show portfolio exposure and an illustrative stress scenario.
9. Preserve a forecast-run audit record so the team can later compare the probability with the realized outcome.

The system must not call an allegation true merely because it appears in multiple headlines. It must not call a claim false merely because it triggers a screening rule.

## 3. User experience and information architecture

### Main navigation

- **Dashboard** — market pulse, watchlist and a clear entry point into research.
- **AI Research** — company snapshot, historical chart, technical indicators, headlines and linked evidence context.
- **Agent Debate** — separate bullish, bearish and neutral arguments, followed by a judge summary.
- **Forecast Centre** — direction, probability, horizon, walk-forward test and benchmark comparison.
- **Forecast History** — audit log of generated forecasts with session-scoped matured-outcome checks (realized direction, Brier score and hit rate).
- **Intelligence Trace** — claim intake, screening reasons, source metadata and duplicate detection.
- **News Verification** — headline feed screening and review guidance.
- **Evidence Centre** — searchable source passages and human assessment states.
- **Paper Portfolio** — simulated trades and holdings only.
- **Risk Manager** — exposure, volatility, drawdown and stress analysis.

### Page design principles

- Use one light visual system with restrained accent colours.
- Make the primary action obvious on every page.
- Put source, date, ticker and data status close to the claim or metric they qualify.
- Use the same labels everywhere: **Observed data**, **Screening signal**, **Human assessment**, **Model estimate**, and **Not verified**.
- Never use a green “verified” badge unless a real verification procedure has been completed.
- Display uncertainty and limitations beside results, not hidden in a footer.
- Make the interface usable on a laptop screen first, then check mobile layout.
- Avoid decorative charts that do not answer a question.

## 4. System architecture

```text
                 ┌──────────────────────────┐
                 │      Streamlit UI        │
                 │ Dashboard / Research     │
                 │ Trace / Debate / Risk    │
                 └────────────┬─────────────┘
                              │
                 ┌────────────▼─────────────┐
                 │   Shared session state   │
                 │ claims / evidence / runs │
                 │ watchlist / paper trades │
                 └───────┬─────────┬────────┘
                         │         │
             ┌───────────▼───┐  ┌──▼────────────────┐
             │ Intelligence  │  │ Quantitative      │
             │ engine        │  │ forecast engine   │
             │ screening     │  │ features / model  │
             │ duplicates    │  │ walk-forward test │
             │ evidence rollup│ │ Brier / baseline   │
             └───────────┬───┘  └──┬────────────────┘
                         │         │
                  ┌──────▼─────────▼─────┐
                  │ Research & decision  │
                  │ views with clear     │
                  │ evidence boundaries  │
                  └──────────────────────┘
```

### Engineering boundaries

- The claim-screening engine is deterministic and testable without Streamlit.
- The forecast engine is a separate quantitative model; user-submitted passages must not silently change its probability.
- The current agent debate is rule-based. It must be labelled as such until real model calls, agent isolation and evaluation are implemented.
- External data is untrusted input. It must never be executed as code or treated as system instructions.
- Session state is suitable for a hackathon demonstration, not durable multi-user storage.

## 5. Work already added on the feature branch

Branch: `feature/evidence-intelligence-trace`

### A. Shared claim and evidence screening engine

New file: `intelligence_engine.py`

- Normalizes text before comparisons.
- Validates source URL syntax without fetching the URL.
- Detects configured promotional, alarming and urgency phrases.
- Flags instruction-like text in pasted excerpts as untrusted content.
- Detects near-duplicate submitted claims.
- Summarizes user-entered evidence states without converting counts into a truth score.
- Selects evidence explicitly tagged to a ticker, plus untagged records.

### B. Intelligence Trace workspace

- Accepts a user-submitted claim, ticker, source title, URL and excerpt.
- Shows transparent rule-based screening flags.
- Stores a claim audit record in the current Streamlit session.
- Adds supplied passages to the Evidence Centre as **Not reviewed** when source details pass the basic format checks.
- Supports re-screening submitted claims.

### C. Shared evidence context

- Evidence records can be tagged to a company or ticker.
- Research Room displays matching evidence beside technical research.
- Agent Debate displays matching evidence beside its rule-based arguments.
- Evidence summaries distinguish supporting, partial, contradicting, insufficient and unreviewed assessments.
- Evidence context is not silently used to alter the quantitative forecast.

### D. Forecast History and accountability

- Records forecast runs with ticker, horizon, timestamp, probability, direction, Brier score, baseline Brier, accuracy and sample size.
- Avoids creating duplicate records on ordinary Streamlit reruns.
- Includes a user-triggered matured-outcome check for 5, 20 and 60 trading-session horizons.
- Scores realized direction with Brier score and direction hit rate only after the full horizon is available.
- Outcome checks are session-scoped, depend on subsequent Yahoo Finance prices and do not prove predictive skill.

### E. Documentation and tests

- README describes the real system and its limitations.
- Unit tests cover URL format validation, suspicious wording, instruction-like source text, duplicate detection and mixed evidence.
- Test command: `python -m unittest discover -s tests -v`.

## 6. Priority implementation backlog

The order below is intentional. Complete the highest-risk foundations before adding more UI.

### P0 — Required before judging

- [x] Run automated unit tests and Python compilation in GitHub Actions (latest checked run passed).
- [ ] Run the Streamlit app from a clean environment and complete a manual browser smoke test.
- [ ] Test every navigation route and Back button.
- [ ] Test no-data and invalid-ticker states.
- [ ] Test an unverified fraud allegation; the app must not label it confirmed.
- [ ] Test an instruction-injection excerpt; the text must remain inert source content.
- [ ] Test repeated claims and inspect duplicate flags.
- [ ] Test a source URL with a non-http scheme; do not render it as a clickable source.
- [ ] Check that evidence appears only for its matching ticker or untagged general records.
- [ ] Check Streamlit Cloud logs and deployed app after every commit.

### P1 — Highest scoring improvements

**Citation faithfulness**
- Add a source identifier to each displayed research claim.
- Store the exact excerpt, source title, URL, publication date and retrieval time.
- Distinguish direct quotations from generated summaries.
- Do not fabricate missing publication dates or passages.
- Add a reviewer action to mark evidence as checked, with reviewer and timestamp if authentication is later added.

**Manipulation resistance**
- Add more test fixtures for urgency, impersonation, coordinated copy-paste and unsupported certainty.
- Compare claims across source domains without assuming that multiple copies are independent corroboration.
- Add a source diversity warning, not an ungrounded publisher trust score.
- Preserve the original headline and source link for audit.
- Keep screening explanations transparent and deterministic.

**Forecast quality**
- Keep chronological walk-forward validation.
- Add reliability/calibration buckets only when there are enough test predictions.
- Save each forecast run with the model version, data timestamp, ticker and horizon.
- After the full horizon matures, fetch the realized outcome and score the forecast.
- Report Brier score and a simple baseline; never report accuracy alone as proof of skill.
- Add regime and sample-size caveats.

### P2 — Portfolio and risk quality

- [x] Add a clearly labelled static-current-weight portfolio return proxy with a configurable annual risk-free-rate assumption for Sharpe.
- [x] Calculate proxy maximum drawdown from the same weighted return series.
- [ ] Reconstruct daily paper-portfolio equity using actual transaction dates and historical prices.
- [ ] Include cash flows, deposits, withdrawals and rebalancing in the account equity curve.
- [x] Enforce the selected risk-manager single-stock exposure limit directly in the paper-trade workflow.
- [ ] Add sector exposure only after a reliable, transparent sector mapping is available.
- Test rate, broad-market, and concentrated-position shocks separately.
- Label all stress tests as scenarios, not predictions.

### P3 — Production-grade engineering (beyond a short hackathon)

- Replace session-only records with a durable database.
- Add user authentication and per-user data isolation.
- Add audit logs and schema migrations.
- Add secrets management, rate limiting, caching policy and provider failure handling.
- Add structured logging and monitoring.
- Add automated CI for unit tests, linting and syntax checks.
- Add data-provider terms/compliance review and security review.
- Add a real model provider only if API keys, latency, cost, privacy and output evaluation are handled.

## 7. Acceptance criteria for the live demo

A feature is not complete because its page renders. It is complete when a judge can perform the action and observe a truthful result.

| Test | Passing behaviour |
|---|---|
| Submit a claim | Claim appears in the trace log with timestamp and screening reasons |
| Submit a suspicious claim | Rule triggers are explained; app does not declare it false |
| Submit an ordinary claim | No-rule result still says independent verification is required |
| Submit prompt-injection text | App flags instruction-like content and does not execute/follow it |
| Add evidence | Passage is visible in Evidence Centre with Not reviewed status |
| Tag a ticker | Matching research and debate pages show that evidence |
| Add contradictory evidence | Summary shows mixed evidence, not a simplistic majority truth verdict |
| Run a forecast | Probability and out-of-sample metrics appear with horizon and limitations |
| Revisit Forecast History | Forecast run is present once, not duplicated by reruns |
| Paper trade | Holdings and cash update without any real-money order |
| Risk stress test | Scenario assumptions and estimated impact are visible |
| Provider outage | App shows unavailable data rather than inventing a price |

## 8. Suggested 3-minute judging demo

**0:00–0:20 — Problem**
"Financial decisions are made in an environment full of headlines, rumours and noisy signals. SignalDesk makes the evidence trail visible."

**0:20–1:10 — Live claim challenge**
Submit a deliberately dramatic, unverified headline. Show the phrase flag, missing evidence warning and duplicate check. Explain that the system refuses to call it true or false without verification.

**1:10–1:40 — Evidence and debate**
Open the source passage in Evidence Centre, mark its assessment, and show the same evidence context in Research and Agent Debate. Explain which parts are human-assessed and which are quantitative signals.

**1:40–2:15 — Forecast evaluation**
Run a forecast and show its horizon, probability, Brier score, baseline and test sample size. Explain that the model is experimental and that the backtest is chronological.

**2:15–2:40 — Risk**
Show the paper portfolio, exposure and a stress scenario. Emphasize that no real orders are placed.

**2:40–3:00 — Trust**
Finish with the audit trail, limitations and a clear statement: "SignalDesk does not promise returns. It makes the reasoning, evidence and uncertainty inspectable."

## 9. What not to claim

Do not claim any of the following unless the corresponding implementation exists and has been tested:

- "Autonomous AI agents" for deterministic rule-based perspectives.
- "Fact-checked" or "verified" for phrase screening or URL-format validation.
- "Real-time" market data unless provider timestamps and latency support it.
- "Calibrated probability" without adequate calibration evaluation.
- "Persistent portfolio" when records live in session state.
- "Sector limits enforced" before reliable sector classification and trade blocking exist.
- "Production-ready" without security, privacy, reliability and operational review.

## 10. Developer definition of done

A developer should provide:

1. A clean commit history with focused changes.
2. A clear architecture and README.
3. Unit tests for pure logic and manual end-to-end test results.
4. A working deployed application.
5. A reproducible live demo with a prepared test scenario.
6. Honest limitations and data provenance.
7. Screenshots and a short demo recording.
8. A list of known issues and the next engineering steps.

**The winning design principle:** build one trustworthy end-to-end decision trace, demonstrate it under pressure, and be completely honest about what is automated, what is human-reviewed and what remains uncertain.


## December 2026 implementation update

- Optional Gemini workflow: separate Bull, Bear, Skeptic and Judge prompts; all use one configured Gemini model. API key is read from Streamlit Secrets or environment variables and is never stored in source code.
- SQLite workspace store: saves watchlist, evidence, claim records, forecast log, paper cash, positions, transactions and risk settings for the active Streamlit workspace.
- Paper risk controls: single-stock and manually assigned sector exposure caps are enforced at buy time.
- Hosting caveat: local SQLite supports reruns in the active workspace but is not a managed durable database; Community Cloud container rebuilds may reset the file.
- Test coverage includes storage isolation, JSON response parsing, citation ID allow-listing and multi-role orchestration with a mocked provider.
