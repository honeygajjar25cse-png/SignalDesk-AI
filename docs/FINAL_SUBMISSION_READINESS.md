# Final submission readiness — SignalDesk AI

This checklist is intended for the final PromptWaves handoff. It separates repository evidence from results that must come from organiser data or an actual deployed browser session.

## Repository and automated checks

- Repository: https://github.com/honeygajjar25cse-png/SignalDesk-AI
- Latest main commit verified in this readiness update: `a724fa59636e93c437636e0659ebb10ce9779d99` (includes the judge evidence ZIP, Chromium judge workflow test, and visible Market Shock confirmation).
- Pull request #20: https://github.com/honeygajjar25cse-png/SignalDesk-AI/pull/20
- Pull request #22 (merged): https://github.com/honeygajjar25cse-png/SignalDesk-AI/pull/22 — downloadable judge evidence ZIP and regression tests.
- Pull request #23 (merged): https://github.com/honeygajjar25cse-png/SignalDesk-AI/pull/23 — Chromium browser regression; PR CI passed.
- Pull request #24 (merged): https://github.com/honeygajjar25cse-png/SignalDesk-AI/pull/24 — verifies a judge-added Market Shock appears in the re-screened feed and is removed by Clear demo.
- Full Research Desk is the default. Dashboard, AI Research, Agent Debate, Forecast Centre, Forecast History, Dataset Lab, News Verification, Evidence Centre, Paper Portfolio, Risk Manager and Competition Desk remain available.
- Optional judge presentation: set `SIGNALDESK_COMPETITION_MODE=true`. Do not change this unless you intentionally want Competition Desk-only navigation.
- Main-branch GitHub Actions for the evidence-bundle implementation: https://github.com/honeygajjar25cse-png/SignalDesk-AI/actions/runs/48517320960 (completed successfully).
- PR #23 Chromium workflow test passed in run https://github.com/honeygajjar25cse-png/SignalDesk-AI/actions/runs/48518331243.
- PR #24 Market Shock browser test passed in run https://github.com/honeygajjar25cse-png/SignalDesk-AI/actions/runs/48519388203 (87 unit/regression tests plus Chromium browser test, compilation, import checks, dependency consistency, Ruff, undefined-name scan, Bandit and pip-audit).
- Main-branch post-merge CI for PR #23 passed in run https://github.com/honeygajjar25cse-png/SignalDesk-AI/actions/runs/48518552064. The PR #24 merge's main-branch workflow should be checked separately.

## Newly automated gates

- CI now runs axe-core 4.10.3 WCAG 2.1 A/AA scans at desktop and mobile viewport widths; critical/serious violations fail the build. The portfolio comparison chart was upgraded with a descriptive title, chart description, axis labels, legend and data tooltips. This does not replace manual assistive-technology testing.
- A scheduled deployment smoke workflow checks Streamlit health and homepage availability once `SIGNALDESK_DEPLOYMENT_URL` is configured as a repository Actions variable.
- `tools/run_official_benchmark.py` creates SHA-256-stamped benchmark reports and refuses to use the anonymised-market proxy as an official benchmark.

## Before sending to judges

1. Open the deployed Streamlit URL in a fresh private/incognito browser window.
2. Confirm the deployed app is running the intended commit and the expected navigation mode.
3. Load the synthetic judge demo first if organiser data is not available. Clearly state that all demo companies, prices, documents, and feed items are fictional test fixtures.
4. If organiser data is available, use the organiser's exact schema, target definition, index/benchmark series and cutoff. Keep the original files and record SHA-256 hashes.
5. Run the forecast and export its diagnostics. Do not call an equal-weighted company proxy the official index.
6. Run citation checks and inspect claim support against original source context. Exact quote matching alone is not proof of entailment.
7. Run manipulation evaluation with held-out organiser-labelled attack and benign examples. Report precision, recall, specificity, false positives and false negatives.
8. Run portfolio comparison against the organiser-defined benchmark and disclose transaction-cost, rebalancing and simulation assumptions.
9. Add a live Market Shock feed item, rerun screening, and capture the changed result.
10. Verify the downloadable Judge Readiness Audit. Its evidence-coverage points are not a predicted competition score.
11. Complete keyboard-only, screen-reader, mobile-width and 200% zoom checks. Save screenshots and a short issue log.
12. Capture a short demo video showing the complete judge workflow and the risk/synthetic-data disclosures.

## Known blockers that cannot be honestly marked complete from this repository alone

- Official benchmark/index mapping and final evaluation: requires organiser dataset, benchmark definition and scoring rules.
- Real manipulation performance: requires a held-out organiser-labelled corpus, not only synthetic regression fixtures.
- Independent semantic citation validation: requires reviewers and the original source corpus.
- Live deployment verification: the automated health monitor must be configured with the canonical deployment URL and pass; a human must still open the public app, verify its deployed commit and complete a judge workflow.
- Accessibility verification: automated axe-core WCAG 2.1 A/AA checks are now in CI; manual keyboard-only, screen-reader, contrast, 200% zoom/reflow and deployed-app review are still required.
- Production account security: per-browser-session SQLite isolation is not authentication or account-level authorization.

## Safe claims to make

- The repository has a complete research workspace and a dedicated Competition Desk.
- The code includes probabilistic forecasting diagnostics, exact-passage citation checks, manipulation screening, multi-role debate, a session-scoped paper portfolio and risk controls.
- Automated repository quality/security and Chromium browser checks passed on PR #23 and PR #24. New axe-core accessibility and scheduled deployment-health gates are added on a follow-up branch and must pass/merge before final handoff.
- Synthetic demonstrations are labelled and must not be presented as organiser results.
- Forecasting, manipulation detection and portfolio performance remain subject to validation on official challenge data.

## Claims not to make without new evidence

- Do not claim a guaranteed score, leaderboard rank, profitable strategy, official benchmark superiority, verified semantic entailment, real-world manipulation-detection accuracy, WCAG certification, or live deployment success based only on repository CI.
