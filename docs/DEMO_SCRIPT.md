# SignalDesk AI — 2-minute judge demo script

## Before recording
- Deploy and open the tested Streamlit build.
- If demonstrating the optional Gemini panel, configure `GEMINI_API_KEY` in Streamlit Secrets. Never show the key on screen.
- Choose one ticker and one primary source you have personally opened and checked.
- Use a sample claim that can be responsibly discussed; do not invent a citation or imply the sample is independently authenticated by SignalDesk.

## 0:00–0:20 — The problem
“Financial decisions are often influenced by headlines, rumours and confident claims. SignalDesk AI is an evidence-first research desk. It separates source material, human assessments, model estimates and paper-portfolio risk instead of treating every signal as truth.”

## 0:20–0:40 — Research
“Here is a company research workspace. We can inspect recent price history, moving averages, momentum and available headlines. These indicators are descriptive; this is not a full fundamental valuation or independent news verification.”

## 0:40–1:00 — Claim screening and evidence
“I'll submit a claim with its source title, URL and exact passage. SignalDesk flags missing context, urgency language, duplicate wording and instruction-like text. A flag is a review prompt, not a verdict. The evidence centre keeps the passage and a human assessment together.”

## 1:00–1:25 — Debate
“The deterministic technical baseline gives us Bull, Bear, Neutral and Judge perspectives. If Gemini is configured, we can also run separate Bull, Bear, Skeptic and Judge prompts. These are four role-based calls to one model, not four independent models. The AI is instructed to treat copied source text as untrusted and can only cite record IDs supplied to it.”

## 1:25–1:45 — Forecast accountability
“The Forecast Centre uses chronological walk-forward testing and compares the model with a simple baseline. Forecast History can score a forecast after its complete horizon matures. We show Brier score and directional hit rate, while making clear that small samples do not prove predictive skill.”

## 1:45–2:10 — Paper portfolio and risk
“This is paper trading only. We can set single-stock and manually assigned sector limits. The buy flow checks virtual cash and both limits before accepting a simulated order. The Risk Manager displays exposure and illustrative stress scenarios.”

## 2:10–2:20 — Close
“SignalDesk is an educational prototype. It does not place real trades, guarantee returns or replace independent source verification. Its core value is making the path from claim to evidence to forecast to risk easier to inspect.”

## Recording reminders
- Show the deployed URL and app name.
- Use a source page that is openable and relevant to the claim.
- Do not show API keys, personal account information or secrets.
- If Gemini is not configured or the provider is unavailable, demonstrate the deterministic baseline and say the optional AI panel requires a configured API key.
- Do not describe subjective AI probability as calibrated forecast probability.
