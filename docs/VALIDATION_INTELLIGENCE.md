# SignalDesk Validation Intelligence Engine

This module adds four reusable, deterministic validation gates without changing existing app workflows.

## Capabilities

- Structural time-series audit: parseable dates, finite numeric values, duplicate observation keys, chronology and configurable missingness threshold.
- Strict chronological train/test split gate: confirms every training date strictly precedes every test date.
- Population Stability Index (PSI): compares current numeric feature distributions with reference quantile bins and a small pseudocount.
- Matched-baseline forecast scorecard: MAE/RMSE and skill against a baseline on identical observations.

## Interpretation and limits

A passing data audit does not authenticate a dataset. A chronological split check does not prove feature engineering itself is leakage-free. PSI is sensitive to sample size and binning; conventional thresholds are screening heuristics. Forecast skill is meaningful only on untouched, matured out-of-sample outcomes and a fair baseline. These functions do not produce an organiser score or guarantee a leaderboard result.

Run tests: `python -m unittest tests.test_validation_intelligence -v`.
