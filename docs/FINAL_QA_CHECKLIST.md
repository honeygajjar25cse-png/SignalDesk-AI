# Final QA checklist — SignalDesk AI

## Deployment and startup
- [ ] Streamlit app opens from the public deployment URL.
- [ ] App starts without a traceback or missing dependency.
- [ ] Sidebar navigation opens all ten workspaces.
- [ ] Browser refresh does not break the current workspace.
- [ ] Test the deployed build, not only the GitHub Actions result.

## Research and evidence
- [ ] Search a valid ticker and confirm price/history data or a clear provider-unavailable message.
- [ ] Submit a claim with a source URL and exact passage.
- [ ] Confirm suspicious wording and instruction-like excerpts are flagged as review signals.
- [ ] Test near-identical headlines across three distinct domains and confirm a cross-publisher repetition warning appears.
- [ ] Test repeated headlines from only one domain and confirm they are not presented as cross-publisher corroboration.
- [ ] Confirm the UI explains that syndication is possible and repetition is not proof of manipulation.
- [ ] Confirm the app never labels a claim true/false based only on the screening rules.
- [ ] Add an evidence record, inspect its passage and human assessment, then confirm it appears in Research and Debate.
- [ ] Confirm source links open the submitted URL and the app does not claim it authenticated the page.

## AI debate
- [ ] With no Gemini key, the deterministic debate still works and the app explains how to configure the optional panel.
- [ ] If using Gemini, add the key only in Streamlit Secrets; never commit it.
- [ ] Run the four role calls and check provider errors/quota handling.
- [ ] Confirm AI citation IDs resolve only to records supplied to the model.
- [ ] Describe the roles as separate prompts to one model, not four independent models.
- [ ] Describe the AI Judge probability as subjective and uncalibrated.

## Forecasting
- [ ] Run all supported forecast horizons.
- [ ] Check walk-forward metrics and baseline comparison.
- [ ] Confirm forecast history is saved in the active workspace.
- [ ] Run matured-outcome checks and confirm incomplete horizons remain pending.
- [ ] Do not claim the model is profitable or proven.

## Paper portfolio and risk
- [ ] Confirm initial virtual cash is correct.
- [ ] Complete one paper buy and one sell.
- [ ] Test insufficient virtual cash.
- [ ] Test a single-stock limit rejection.
- [ ] Test a sector limit rejection using manually selected sector labels.
- [ ] Confirm reset requires explicit checkbox confirmation.
- [ ] Confirm no real broker or order execution exists.

## Final presentation
- [ ] Check Dashboard and key pages at desktop and narrow/mobile widths.
- [ ] Check empty states and third-party data-unavailable states.
- [ ] Check GitHub Actions on the exact final commit.
- [ ] Keep the feature PR unmerged until manual testing is complete.
- [ ] Record the demo using the approved script and hide secrets.
- [ ] Add screenshots, deployment link, repository link and README to the submission.
