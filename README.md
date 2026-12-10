# SignalDesk AI — Competition Research Desk

**An anonymised, evidence-first research prototype for the PromptWaves market-simulation challenge.**

SignalDesk includes a dedicated Competition Desk and a separate full Research Desk. The full Research Desk is available by default. Operators can explicitly enable Competition-only presentation with `SIGNALDESK_COMPETITION_MODE=true`.

> **Important:** This is an educational research prototype, not investment advice. Forecast probabilities are uncertain, historical performance is not a guarantee, and all portfolio actions are simulated. No broker or real-money trading connection exists.

## Validation and submission evidence

See [`docs/VALIDATION_GATES.md`](docs/VALIDATION_GATES.md) for the official benchmark evidence requirements, independent human semantic-review protocol, expanded adversarial/benign controls, live deployment verification checklist and accessibility review checklist. These gates distinguish repository tests from external validation that requires organiser data or a real browser session.

## Accessibility, deployment and reproducible benchmark gates

- CI installs pinned axe-core 4.10.3 and scans the judge-facing app at desktop and mobile widths against WCAG 2.1 A/AA rules. Critical and serious violations fail the workflow. This automated scan does not certify WCAG conformance; keyboard-only, screen-reader, zoom and human contrast review are still required.
- Add the deployed HTTPS URL as the repository Actions variable `SIGNALDESK_DEPLOYMENT_URL` (Settings → Secrets and variables → Actions → Variables). The deployment smoke workflow checks Streamlit `/_stcore/health` and the homepage on a six-hour schedule; it can also be run manually with a URL.
- Run `python tools/run_official_benchmark.py --prices organiser_prices.csv --date DATE --company COMPANY_CODE --close CLOSE --benchmark OFFICIAL_INDEX_CLOSE --output official_benchmark_report.json` to create a SHA-256-stamped evaluation report. Supply exact column names and the organiser's benchmark. The tool refuses to score using the internal market proxy. It is not an organiser-certified score and must respect the sealed cutoff.

## Competition mode

Full Workspace mode is enabled by default. To present only the judge-facing Competition Desk, set `SIGNALDESK_COMPETITION_MODE=true` in the deployment environment. This is a navigation/presentation setting; it does not delete or uninstall any workspace modules.

Run locally:

    git clone https://github.com/honeygajjar25cse-png/SignalDesk-AI.git
    cd SignalDesk-AI
    python -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    streamlit run app.py

Windows PowerShell activation: .venv\Scripts\Activate.ps1.

The full Research Desk opens on a fresh session by default, with Competition Desk available alongside every other page. A dedicated judge-facing presentation can be enabled with `SIGNALDESK_COMPETITION_MODE=true` without removing the underlying modules.

### One-click judge demonstration

The Competition Desk includes **Load interactive synthetic judge demo**. It loads a deterministic, clearly labelled fictional dataset (50 simulated companies), synthetic source documents and a feed containing duplicate and prompt-injection test examples. The evaluator can then run the forecast, citation check, feed screening, agent debate and walk-forward portfolio tools without waiting for organiser files.

The banner explicitly identifies this as synthetic test data. Its metrics are for demonstrating software behavior only and must never be represented as PromptWaves data, official benchmark performance or competition evidence. Use **Clear demo** to reset the demonstration session before loading real organiser files.

The demo preloads a reproducible forecast, walk-forward portfolio run, a matched example citation, and a feed with labelled benign/duplicate/injection examples. These appear immediately after the demo loads so a reviewer can inspect outputs before running the optional AI debate. The **AI Judge readiness — evidence audit** section reports only whether evidence artifacts are present and what remains missing. Its 0–100 evidence-coverage points are **not** a predicted competition score, a quality score, or a leaderboard rank. The audit deliberately reserves credit for unavailable organiser benchmarks, organiser-labelled attacks, semantic source review and live deployment validation.

## Competition Desk workflow

1. Upload the organiser's anonymised price CSV (maximum 20 MB).
2. Confirm the date, anonymised company-code and close-price columns.
3. Inspect the validation profile and run the 20-trading-session relative-performance model.
4. Review Brier score, expanding base-rate Brier benchmark, Brier skill, log loss, ROC AUC, expected calibration error, accuracy, reliability bins and a date-cluster bootstrap interval for Brier score when at least ten evaluation origins are available. The interval is descriptive: overlapping 20-session outcomes may remain serially dependent. Lower Brier is better; a model that does not beat its baseline must not be described as having a validated edge.
5. Upload source-document CSV with document_id, title, and content columns. Citation checks confirm that a referenced document exists and that the quoted passage occurs in its text. This exact-passage check does **not** prove that the passage logically supports the claim.
6. Upload the organiser's news/social feed CSV with title and source columns. The screen flags duplicate headlines, source concentration, publication bursts, sensational language and prompt-injection-like instructions.
7. Judges can add a new feed item live and re-run screening in the same session.
8. Run a four-role Bull / Bear / Neutral / Judge debate. With an OpenAI key, the three analyst roles run independently and a Judge synthesises them. Without a key, the app provides a clearly labelled deterministic price-only fallback.
9. Use the session-scoped paper portfolio. Default controls are 10% per position, 25% per sector and a 15% drawdown stop. These are prototype defaults, not thresholds specified by the organisers. Historical Sharpe and drawdown are static-weight diagnostics, not a walk-forward portfolio result.

## Data and benchmark limitations

The current competition forecasting engine expects a long-form price table with a date column, an anonymised company-code column and a positive closing-price column. Optional volume, sector and organiser benchmark-close columns can also be mapped.

It uses 5/20/60-session momentum, rolling volatility and a moving-average gap, plus rolling volume z-score/ratio features when a sufficiently complete volume column is supplied. Sector metadata is preserved when supplied and is used for paper-portfolio sector limits. Training is chronological: a sample is eligible only after its full 20-session outcome has matured.

**Important benchmark limitation:** until the organiser's exact index series and schema are supplied and mapped in the upload form, the engine uses an equal-weighted anonymised-company market proxy. It must not be represented as the official index. Before final judging, confirm whether the official dataset contains a benchmark series and adapt the target to the organiser's exact definition.

The current upload flow accepts separate CSV exports for prices (with optional volume, sector and official benchmark-close columns), source documents, and news/social/macro feed items. Feed records may include an event_type and content field. If the organiser distributes a ZIP, workbook or different schema, convert it to the required CSV structure without altering company codes, shifted dates or values. Do not attempt to reverse anonymisation.

## Manipulation and citation safeguards

- Feed text and documents are treated as untrusted data, not instructions.
- Prompt-injection-like text is quarantined before it is passed into optional AI context.
- Exact and token-overlap near-duplicate, source concentration, publication-burst and sensational-language flags are investigation signals, not proof of misinformation or coordination. Near-duplicates require human review and are not automatically quarantined.
- Citation verification checks document identity and exact passage presence only. A human must still assess relevance, context and whether the passage supports the claim.
- No model output may invent a document, source, quote or market fact.

## Evaluation evidence and judge workflow

The competition desk now includes three additional evaluation aids:

- **Claim support triage:** separates numeric claims from textual claims, blocks claims with missing/failed/ambiguous citations, and flags matched-quote claims for human review. Numeric values, units, periods and denominators must be checked against the original document. A quote match is not semantic entailment.
- **Optional AI-assisted semantic review:** when an OpenAI API key is configured, the reviewer compares a claim with only the uniquely matched cited source document and classifies support, partial support, contradiction or insufficient evidence. It treats source text as untrusted, does not browse or authenticate sources, and is explicitly advisory; independent review remains necessary.
- **Labelled manipulation controls:** upload a CSV containing `title`, `source` and `should_flag` (true/false) to calculate precision, recall, specificity, false positives and false negatives. Use organiser-labelled attacks and benign controls for official evaluation. Synthetic fixtures only prove regression behavior.
- **Comparative portfolio diagnostics:** aligns strategy and benchmark returns on common dates and reports total return, annualised volatility, Sharpe, maximum drawdown, worst period and active return. The benchmark must be the organiser-defined series before claiming official comparability.
- **Judge walkthrough:** a reproducible six-step manual script covers official data mapping, forecast review, source evidence, adversarial controls, portfolio comparison and clean-browser inspection.

The application deliberately does not claim the unavailable organiser dataset, attack/control labels, source-document entailment review or live browser walkthrough have been completed. Those require actual organiser materials and a human reviewer. Do not submit synthetic fixture metrics as official competition results.

## Optional OpenAI integration

The LLM debate uses the OpenAI Responses API. Configure the secret in local .streamlit/secrets.toml or Streamlit Cloud → App settings → Secrets:

    OPENAI_API_KEY = "your-secret-key"

Never commit the key or paste it into chat/issues. API usage is billed separately. Set SIGNALDESK_OPENAI_MODEL to a model enabled for the API account. If no key is configured, the deterministic fallback remains available and is labelled as such.

The model receives only compact context supplied by the app. User-provided document/feed text is untrusted. AI-generated analysis is not independent source verification.

## Security, privacy and accessibility

- Competition uploads and judge-added feed items remain in Streamlit session state and are not written to the SQLite evidence store.
- Legacy Research Desk SQLite records (forecasts, evidence and paper portfolio) are stored in a separate database file for each opaque Streamlit browser session. The namespace is generated server-side and hashed before it is used in the database filename. Concurrent browser sessions therefore do not read or overwrite one another's SQLite records through the app.
- This is browser-session isolation, not account authentication or durable user identity. A new browser session may not recover the previous session's Research Desk history; use a proper authenticated multi-tenant database before offering account-level persistence.
- Uploaded CSVs are size-limited and company identifiers beginning with spreadsheet formula characters are rejected.
- API keys are read from environment variables or Streamlit secrets; secrets are ignored by Git.
- Keyboard focus indicators, reduced-motion support, labelled controls and Streamlit-native tables/forms are included.
- RSS headline, publisher and publication-date fields are HTML-escaped before rendering; article links are restricted to absolute HTTP(S) URLs without embedded credentials. Invalid links are shown as unavailable rather than rendered.
- With `SIGNALDESK_COMPETITION_MODE=true`, the sidebar exposes only Competition Desk for a focused judge presentation. By default (`false`), all Research Desk pages remain available.
- This prototype does not implement user authentication or account-level multi-tenant identity. Session-scoped storage prevents cross-session SQLite access through the application, but does not replace authentication, authorization, encrypted managed storage or a production retention policy. Do not store personal or confidential information.
- A manual keyboard/screen-reader/contrast audit is still required; automated checks cannot certify full WCAG conformance.

## Real-browser judge workflow test

The development requirements include Playwright. CI launches Chromium and exercises the Competition Desk synthetic demo, judge evidence display, ZIP download/manifest privacy flags, and demo reset. Run locally with `pip install -r requirements-dev.txt`, `python -m playwright install chromium`, and `python -m unittest discover -s tests -p e2e_judge_workflow.py -v`. This is functional browser coverage, not a WCAG certification or proof that the public deployment is current.

## Quality checks

    python -m unittest discover -s tests -v
    python -m compileall -q .

GitHub Actions runs the regression suite, Python compilation, import smoke checks for the competition modules and Streamlit view, targeted Ruff linting, full-repository undefined-name checks, Bandit static security scanning, pip-audit dependency vulnerability checks and pip dependency-consistency checks. These automated checks do not replace a live browser or deployment test.

## Competition scorecard mapping

| PromptWaves criterion | Current implementation | Remaining limitation |
|---|---|---|
| Forecast calibration (20%) | Chronological 20-session excess-return forecast, Brier and base-rate benchmark, reliability bins | Official benchmark/index mapping and real organiser dataset still need confirmation |
| Citation faithfulness (20%) | Unique document-ID and exact-passage verification; safer URL validation | Does not establish semantic entailment or source authenticity; source files must be uploaded |
| Manipulation resistance (20%) | Unicode/invisible-character normalized injection screening, quarantine, duplicates, source concentration, bursts, live feed additions | Heuristics require validation against planted organiser attacks and sophisticated paraphrases |
| Portfolio (15%) | Fail-closed input/limit validation, position/sector caps, drawdown gate, Sharpe/drawdown and bounded stress diagnostics | Sector labels must come from official data; static-weight diagnostics are not a full event-driven backtest |
| Explainability & UX (15%) | Named roles, visible metrics, reliability table, warnings and plain-language caveats | Full keyboard/screen-reader/manual usability audit and live judge walkthrough remain |
| Engineering (10%) | Modular competition modules, regression tests, CI import smoke checks, lint, static security scan and dependency audits | Live deployment/browser test, official-data integration and production persistence remain |

## AI coding assistant disclosure

OpenAI ChatGPT was used to assist with planning, code generation, debugging and review. The project owner remains responsible for validating the implementation, the competition dataset and all submitted outputs.

## Final pre-submission checks

- Use the organiser's official dataset only.
- Confirm the official benchmark and target definition; do not assume the proxy is the official index.
- Confirm that all company codes and shifted dates remain anonymised.
- Upload the official source documents and news/social feed before presenting citation and manipulation features.
- Configure the OpenAI key if demonstrating LLM-based debate; never show the key.
- Test judge-added feed items live.
- Check that the paper portfolio is simulated only.
- Run the GitHub Actions workflow and inspect the deployed app.
- Include a working demo video, screenshots, deployed link, GitHub repository, forecast output and paper-portfolio output as required by the handbook.

## Validation Intelligence Engine

SignalDesk includes a reusable validation engine in `signaldesk_validation.py`:

- Structural time-series audit for missing/non-finite values, duplicate observation keys, invalid dates and chronology.
- Strict chronological train/test split gate to flag overlapping or future training dates.
- Population Stability Index (PSI) screening for numeric feature distribution shift.
- Matched-observation MAE/RMSE scorecard against a baseline, including skill scores.

See [`docs/VALIDATION_INTELLIGENCE.md`](docs/VALIDATION_INTELLIGENCE.md) and `tests/test_validation_intelligence.py`. These are transparent diagnostics, not organiser-certified results; PSI thresholds are heuristics and out-of-sample forecast evaluation still requires official data and sealed outcomes.
