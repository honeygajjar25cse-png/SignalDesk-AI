# Browser end-to-end validation

The CI pipeline runs a real Chromium browser against a local Streamlit process.
The test uses Competition-only presentation so it does not depend on external
market-data providers or an OpenAI API key.

It verifies that:
- the judge-facing Competition Desk renders;
- the labelled synthetic demo can be loaded;
- a judge-added Market Shock item can be submitted and appears in the re-screened feed;
- judge evidence becomes visible;
- the evidence ZIP downloads with the expected filename;
- the ZIP manifest marks the run as synthetic and excludes raw source documents
  and credentials/API keys;
- clearing the demo returns the interface to its initial state and removes the judge-added test item.

Run locally:

```bash
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m unittest discover -s tests -p e2e_judge_workflow.py -v
```

CI also runs `tests/test_accessibility_audit.py` using pinned axe-core 4.10.3 against WCAG 2.1 A/AA at 1440px and 375px widths; critical/serious violations fail the build. This is an automated functional/accessibility scan, not a WCAG certification. Manual
keyboard-only, screen-reader, contrast, mobile reflow and 200% zoom review are
still required on the actual deployed URL.
