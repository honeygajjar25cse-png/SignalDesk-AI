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


## Security and input validation
- [ ] Submit a malformed ticker such as `<script>`, `AAPL;DROP` or an overlong value; confirm it is rejected before a provider request.
- [ ] Submit a valid NSE ticker and index symbol; confirm normal research still works.
- [ ] Submit URL schemes such as `javascript:`, embedded credentials, localhost, private IPs and malformed ports; confirm no clickable source link is rendered.
- [ ] Submit an instruction-like source passage; confirm it is flagged as untrusted data and is not followed.
- [ ] With more than eight evidence records, confirm the AI cannot cite an ID outside the exact evidence subset sent to it.
- [ ] Try an oversell, fractional quantity or invalid sell price in a unit test; confirm the paper portfolio state is not changed.

## Forecast quality
- [ ] Review Brier score against the training-period base-rate baseline for each horizon.
- [ ] Review reliability bins and expected calibration error (ECE); check the forecast sample count in each bin.
- [ ] Confirm small calibration samples are described as noisy and not proof of future calibration.
- [ ] Check matured forecast outcomes after the full horizon; do not present a single result as proof of skill.

## Accessibility manual audit
- [ ] Keyboard-only: reach the skip link, sidebar navigation, all tabs, forms, buttons, expanders and links in a logical order.
- [ ] Confirm the skip link moves focus into the main workspace rather than trapping focus at the top.
- [ ] Test browser zoom at 200% and a narrow/mobile viewport without horizontal scrolling or clipped controls.
- [ ] Inspect the dark canvas, sidebar, dark cards, white cards, alerts, charts, tables, focused controls, selected tabs and disabled controls in the rendered browser.
- [ ] Check visible focus indicators on both dark and light surfaces.
- [ ] Test reduced-motion settings.
- [ ] Screen reader: use VoiceOver or NVDA to inspect landmarks, headings, labels, alert announcements, table headers and chart descriptions.
- [ ] Record actual browser/screen-reader results; automated CSS and AST tests do not establish full WCAG 2.2 AA conformance.

## Final presentation
- [ ] Check Dashboard and key pages at desktop and narrow/mobile widths.
- [ ] Check empty states and third-party data-unavailable states.
- [ ] Check GitHub Actions on the exact final commit.
- [ ] Keep the feature PR unmerged until manual testing is complete.
- [ ] Record the demo using the approved script and hide secrets.
- [ ] Add screenshots, deployment link, repository link and README to the submission.
