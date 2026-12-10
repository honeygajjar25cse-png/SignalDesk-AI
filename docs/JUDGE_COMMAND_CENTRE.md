# Judge Command Centre

The Competition Desk now opens with a live judge-facing evidence overview.

## What it shows

- Evidence coverage points from the existing judge-readiness audit.
- Forecast availability, source-document count, and current dataset mode.
- Per-area evidence status, points, and outstanding review gaps.
- A warning when the synthetic demo is active.

## Important interpretation

The displayed coverage points measure whether reviewable artifacts are present.
They do not measure forecast accuracy, factual correctness, model robustness,
or the organiser's official score. A high evidence-coverage number is not a
96% competition result.

The dashboard deliberately does not infer GitHub CI status from the running
Streamlit app. Check the latest main-branch GitHub Actions run separately.
Organiser data, official benchmark definitions, labelled attack/benign controls,
and independent semantic source review remain external evidence requirements.

## Judge workflow

1. Open Competition Desk.
2. Use the synthetic demo to inspect the workflow, clearly labelled synthetic.
3. Upload the organiser-provided anonymised CSV and confirm its schema.
4. Run the forecast and inspect the out-of-sample metrics and benchmark warning.
5. Load permitted source documents and feed items; inspect citation and screening outputs.
6. Revisit the Command Centre after each action to see which evidence artifacts are now present.
7. Export the existing judge evidence bundle and verify its manifest before submission.
