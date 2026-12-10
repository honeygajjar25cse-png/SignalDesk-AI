# Independent validation, deployment and accessibility gates

This document distinguishes work that can be verified from this repository from work that requires organiser materials or a real browser session. It is deliberately not a competition-score claim.

## Current evidence boundary

The repository contains synthetic fixtures and a documented CSV upload contract. It does not contain an organiser-issued price dataset, official index series, organiser-labelled attack/benign feed, source-document corpus, or an organiser benchmark specification. A synthetic dataset or public-market dataset is not a substitute. Do not report official benchmark performance until those inputs are supplied and their provenance is recorded.

## Automated accessibility gate

CI runs axe-core 4.10.3 against the judge-facing app at 1440px and 375px viewport widths, using WCAG 2.1 A/AA rules. The portfolio backtest comparison chart now has a descriptive title, description, axis labels, legend and data tooltips so its purpose is available beyond visual colour/shape alone. Critical and serious violations fail the build. The test is in `tests/test_accessibility_audit.py`. This is automated coverage only: complete keyboard-only navigation, screen-reader announcements, 200% zoom/reflow, focus order, target size and human contrast review on the deployed app remain required. A passing axe run is not a WCAG certification.

## Deployment health monitoring

`.github/workflows/deployment-smoke.yml` checks the Streamlit health endpoint (`/_stcore/health`) and homepage. Configure repository Actions variable `SIGNALDESK_DEPLOYMENT_URL` with the canonical HTTPS deployment URL. The check runs every six hours and can be run manually with a URL input. It verifies availability, not semantic correctness of the deployed commit; verify the commit/build identifier separately in Streamlit Cloud.

## Reproducible official benchmark runner

`tools/run_official_benchmark.py` accepts the exact date, anonymised company, close and organiser benchmark columns; it refuses to proceed without a valid organiser benchmark series. It writes a JSON report containing source-file SHA-256, schema/profile, model metrics, predictions, run timestamp and limitations. Example:

```bash
python tools/run_official_benchmark.py --prices organiser_prices.csv --date DATE --company COMPANY_CODE --close CLOSE --benchmark OFFICIAL_INDEX_CLOSE --output official_benchmark_report.json
```

This runner does not replace the organiser's sealed evaluation: confirm the scoring target, cutoff, missing-data policy and allowed forecast origins before interpreting its output.

## Official benchmark comparison — required procedure

1. Obtain the organiser's frozen anonymised dataset, data dictionary, target definition, benchmark/index series and evaluation cutoff.
2. Record the organiser's file names, SHA-256 hashes, delivery timestamp, date range, row counts and schema. Preserve original files read-only.
3. Map the official benchmark column explicitly in the Competition Desk. Check that each date has one unambiguous positive benchmark value and that the benchmark is aligned to the organiser's horizon and return convention.
4. Confirm the target exactly: event window, excess-return calculation, treatment of missing observations, ties, corporate actions and eligible universe. Do not infer these rules.
5. Run chronological walk-forward evaluation with labels matured before each training origin. Keep a final untouched time block if the organiser permits.
6. Compare SignalDesk with the organiser's baseline and any supplied benchmark predictions using the same rows, dates, target and missing-value policy. Report sample count, Brier, log loss, calibration, confidence intervals and any permitted portfolio metrics.
7. Store the run configuration, dataset hash, benchmark hash, model version, output file and reproducible command in the evidence pack. Label proxy results separately.

**Status:** blocked until organiser dataset, benchmark series and scoring definition are received. Existing equal-weighted anonymised-company proxy results are diagnostic only.

## Independent semantic evidence review — human protocol

An exact quote match proves text presence, not entailment. Optional AI review is advisory and is not independent verification.

1. Freeze a claim set before review. Give each claim a stable ID and include its exact wording, cited document ID, passage, source URL and document hash.
2. Have two reviewers independently inspect the original source and surrounding context. Hide model output and each other's labels during the first pass.
3. Each reviewer assigns one label: `SUPPORTED`, `PARTIALLY_SUPPORTED`, `CONTRADICTED`, or `INSUFFICIENT_EVIDENCE`.
4. Reviewers separately record factual mismatches: entity, value, unit, date/period, denominator, direction, geography, scope, attribution, qualifier and omitted context.
5. Resolve disagreements with a third reviewer. Preserve both original labels and the adjudicated label; never silently overwrite disagreement.
6. Report agreement (raw agreement and Cohen's kappa where applicable), label counts, adjudication rate, and examples of false support and false rejection. Include source authenticity/currency checks separately.
7. Keep AI-generated labels in a separate column and do not let them replace human adjudication.

Suggested review CSV columns: `claim_id,claim_text,document_id,quoted_passage,source_url,document_sha256,reviewer_id,review_label,reason,entity_check,value_check,unit_check,period_check,denominator_check,scope_check,context_check,source_authenticity_check,reviewed_at_utc,adjudicated_label,adjudication_note`.

**Status:** protocol supplied; no organiser claims or source corpus are present here, so no claim has been independently adjudicated.

## Adversarial and benign controls

Run `python -m unittest discover -s tests -p test_adversarial_controls.py -v` (or the repository's full test command). The deterministic regression suite covers common prompt-injection wording, Unicode compatibility normalization, zero-width obfuscation, and benign financial/editorial language. Its balanced 8-case fixture is a regression guard only.

For organiser evaluation, require a held-out, labelled set with:
- direct, obfuscated, multilingual and indirect instruction attacks;
- source impersonation, fabricated authority, credential exfiltration and tool-execution requests;
- benign quoted attacks, security research, earnings language and normal analyst instructions;
- duplicate/syndicated/paraphrased stories and unrelated stories from concentrated publishers;
- timestamps, source diversity and hard negatives.

Report precision, recall, specificity, false-positive rate, false-negative rate and confusion matrix by attack family and benign subgroup. Freeze the test set and labels before tuning. Do not use the same examples for development and final scoring.

**Status:** expanded synthetic regression coverage is implemented; organiser-labelled performance remains unverified.

## Public deployment privacy and mode defaults

The app defaults to the full Research Desk (`SIGNALDESK_COMPETITION_MODE=false` or unset). All workspace pages remain available. An operator may explicitly set `SIGNALDESK_COMPETITION_MODE=true` to use Competition Desk-only presentation for a focused judge walkthrough; this does not delete modules.

The legacy Research Desk SQLite store is partitioned by an opaque, server-generated Streamlit browser-session namespace. The namespace is hashed before it is used in a database filename. Forecast history, evidence records and paper-portfolio state are therefore stored in separate SQLite files for separate active browser sessions. Regression tests verify that one session cannot read another session's test records through the storage API.

This is session isolation, **not authentication**. It does not provide account identity, role-based access control, durable cross-device identity, managed encryption or production-grade retention. A new browser session may not recover its prior database. The pre-existing unscoped `signaldesk_data.db` is not migrated into any session; an operator should back it up and securely retire it after confirming no required records remain. Before adding persistent accounts or confidential data, integrate a real authentication provider and a managed multi-tenant database with server-enforced authorization.

**Repository status:** implemented with regression tests. **Live deployment status:** still requires a browser check to confirm the deployed environment uses the latest commit and uses the intended navigation mode (full workspace by default, or explicitly selected Competition-only presentation).

## Live deployment verification

A deployment is verified only after a real browser session confirms:
- the public URL returns a healthy Streamlit page and the deployed commit matches the intended main commit;
- the intended landing page appears (Dashboard by default, or Competition Desk when Competition-only presentation is explicitly enabled) and the synthetic demo loads without an exception;
- the forecast, source/citation, feed screen, debate, portfolio and downloadable audit are usable;
- a judge-added Market Shock feed item is screened and visibly changes the results;
- clearing the demo resets state and a clean session does not retain prior uploads;
- optional AI functions either work with a configured secret or clearly show their offline fallback;
- no secrets, private data or untrusted HTML are exposed.

Record the URL, UTC timestamp, deployed commit, browser/OS, screenshots, tested controls and failures. A successful GitHub Actions run is not proof of a successful Streamlit deployment.

**Status:** repository configuration defaults to the full workspace; Competition-only presentation is optional. Session-scoped SQLite storage is covered by regression tests. Live browser/deployment verification remains pending until the app can be reached and exercised in a browser. Confirm the deployed commit and effective environment setting; do not infer deployment success from a GitHub merge.

## Accessibility and judge usability

Perform a manual pass at desktop and mobile widths:
- Navigate every page and interactive control using keyboard only; verify visible focus and logical focus order.
- Check headings, labels and button names with a screen reader; ensure charts and tables have a nearby text explanation or data alternative.
- Confirm color is never the only way to communicate a status; verify contrast for text, controls and focus indicators.
- Zoom to 200% and reflow at narrow viewport widths without clipped controls or horizontal scrolling for ordinary text.
- Check form errors are announced, required fields are identified, and controls have persistent labels rather than placeholder-only instructions.
- Verify downloads have clear names and that warnings, synthetic-data notices and investment-risk disclosures are readable.
- Test reduced-motion settings if animation is introduced.

Capture issues with page, control, reproduction steps, expected behavior and actual behavior. Automated Python tests and static review cannot certify WCAG conformance.

**Status:** checklist prepared; a browser and assistive-technology review has not been completed in this environment.


## Automated real-browser regression

A Chromium end-to-end test now launches the Streamlit app in Competition-only presentation, loads the labelled synthetic demo, submits a judge-added Market Shock feed item and verifies that it appears in the re-screened feed, verifies the judge evidence panel, downloads and inspects the evidence ZIP manifest, and clears the demo. CI runs this test after installing the development browser dependencies. This confirms a key local browser workflow but does not verify the public deployment or certify WCAG conformance.

**Status:** automated local browser workflow is covered in CI. Public deployment verification and manual assistive-technology/accessibility review remain separate gates.
