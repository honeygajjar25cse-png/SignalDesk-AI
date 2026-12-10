"""Independent validation utilities for SignalDesk research workflows.

These checks expose data-quality risks, chronological leakage and distribution
shift. They are diagnostics, not proof of model quality or future performance.
"""
from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd


def audit_time_series(frame: pd.DataFrame, *, date_column: str, value_column: str,
                      entity_column: str | None = None,
                      max_missing_fraction: float = 0.05) -> dict:
    """Audit dates, numeric values, missingness and duplicate observation keys."""
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("frame must be a pandas DataFrame.")
    if not 0 <= max_missing_fraction <= 1:
        raise ValueError("max_missing_fraction must be between 0 and 1.")
    required = [date_column, value_column] + ([entity_column] if entity_column else [])
    missing_columns = [column for column in required if column not in frame.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {', '.join(missing_columns)}")

    dates = pd.to_datetime(frame[date_column], errors="coerce", utc=True)
    values = pd.to_numeric(frame[value_column], errors="coerce")
    finite_values = values.replace([np.inf, -np.inf], np.nan)
    missing_fraction = float((dates.isna() | finite_values.isna()).mean()) if len(frame) else 0.0
    key_columns = ([entity_column] if entity_column else []) + [date_column]
    duplicate_keys = int(frame.duplicated(subset=key_columns, keep=False).sum())
    valid_dates = dates.dropna()
    monotonic = bool(valid_dates.is_monotonic_increasing)
    issues: list[str] = []
    if frame.empty:
        issues.append("Dataset is empty.")
    if dates.isna().any():
        issues.append(f"{int(dates.isna().sum())} rows have invalid dates.")
    invalid_values = int(finite_values.isna().sum())
    if invalid_values:
        issues.append(f"{invalid_values} rows have missing or non-finite numeric values.")
    if duplicate_keys:
        issues.append(f"{duplicate_keys} rows belong to duplicate observation keys.")
    if not monotonic:
        issues.append("Observation dates are not in chronological order.")
    if missing_fraction > max_missing_fraction:
        issues.append("Missing/invalid observation fraction exceeds the configured threshold.")

    return {
        "rows": int(len(frame)),
        "valid_date_rows": int(dates.notna().sum()),
        "valid_numeric_rows": int(finite_values.notna().sum()),
        "missing_or_invalid_fraction": missing_fraction,
        "duplicate_key_rows": duplicate_keys,
        "dates_monotonic": monotonic,
        "date_start": valid_dates.min().isoformat() if not valid_dates.empty else None,
        "date_end": valid_dates.max().isoformat() if not valid_dates.empty else None,
        "issues": issues,
        "status": "REVIEW_REQUIRED" if issues else "PASS",
        "warning": "A passing structural audit does not establish data authenticity, representativeness or forecast validity.",
    }


def validate_chronological_split(train_dates: Sequence, test_dates: Sequence) -> dict:
    """Reject empty or overlapping time splits that could leak future observations."""
    train = pd.to_datetime(pd.Series(list(train_dates)), errors="coerce", utc=True).dropna()
    test = pd.to_datetime(pd.Series(list(test_dates)), errors="coerce", utc=True).dropna()
    if train.empty or test.empty:
        raise ValueError("Training and test date sequences must both contain valid dates.")
    train_end, test_start = train.max(), test.min()
    passed = bool(train_end < test_start)
    return {
        "passed": passed,
        "train_start": train.min().isoformat(),
        "train_end": train_end.isoformat(),
        "test_start": test_start.isoformat(),
        "test_end": test.max().isoformat(),
        "gap_days": int((test_start - train_end).total_seconds() // 86400),
        "status": "PASS" if passed else "FAIL",
        "reason": ("All training observations precede all test observations." if passed
                   else "Chronological leakage risk: training dates overlap or follow test dates."),
    }


def population_stability_index(reference: Sequence[float], current: Sequence[float],
                               *, bins: int = 10) -> dict:
    """Calculate numeric PSI using reference quantile bins and smoothed proportions."""
    if isinstance(bins, bool) or not isinstance(bins, int) or bins < 2 or bins > 20:
        raise ValueError("bins must be an integer between 2 and 20.")
    ref = pd.to_numeric(pd.Series(list(reference)), errors="coerce").to_numpy(dtype=float)
    cur = pd.to_numeric(pd.Series(list(current)), errors="coerce").to_numpy(dtype=float)
    ref, cur = ref[np.isfinite(ref)], cur[np.isfinite(cur)]
    if len(ref) < bins * 2 or len(cur) < bins * 2:
        raise ValueError("Reference and current samples must each contain at least 2 * bins finite values.")
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        raise ValueError("Reference values have insufficient variation for PSI bins.")
    edges[0], edges[-1] = -np.inf, np.inf
    ref_counts = np.histogram(ref, bins=edges)[0].astype(float)
    cur_counts = np.histogram(cur, bins=edges)[0].astype(float)
    ref_pct = (ref_counts + 1e-6) / (ref_counts.sum() + 1e-6 * len(ref_counts))
    cur_pct = (cur_counts + 1e-6) / (cur_counts.sum() + 1e-6 * len(cur_counts))
    psi = float(np.sum((cur_pct - ref_pct) * np.log(cur_pct / ref_pct)))
    interpretation = "LOW" if psi < 0.1 else ("MODERATE" if psi < 0.25 else "HIGH")
    return {
        "psi": psi, "interpretation": interpretation,
        "reference_count": int(len(ref)), "current_count": int(len(cur)),
        "bins_used": int(len(edges) - 1),
        "warning": "PSI is a screening heuristic; thresholds are conventions and do not prove harmful model drift.",
    }


def score_regression_forecast(actual: Sequence[float], predicted: Sequence[float],
                              baseline: Sequence[float]) -> dict:
    """Compare forecast errors with a baseline on the exact same observations."""
    arrays = []
    for name, values in (("actual", actual), ("predicted", predicted), ("baseline", baseline)):
        array = pd.to_numeric(pd.Series(list(values)), errors="coerce").to_numpy(dtype=float)
        if not np.isfinite(array).all():
            raise ValueError(f"{name} values must all be finite.")
        arrays.append(array)
    y, pred, base = arrays
    if not len(y) or len(y) != len(pred) or len(y) != len(base):
        raise ValueError("Actual, predicted and baseline arrays must have equal non-zero lengths.")
    model_errors, baseline_errors = pred - y, base - y
    model_mae, baseline_mae = float(np.mean(np.abs(model_errors))), float(np.mean(np.abs(baseline_errors)))
    model_rmse = float(np.sqrt(np.mean(np.square(model_errors))))
    baseline_rmse = float(np.sqrt(np.mean(np.square(baseline_errors))))
    return {
        "observations": int(len(y)), "mae": model_mae, "baseline_mae": baseline_mae,
        "mae_skill": float(1 - model_mae / baseline_mae) if baseline_mae else None,
        "rmse": model_rmse, "baseline_rmse": baseline_rmse,
        "rmse_skill": float(1 - model_rmse / baseline_rmse) if baseline_rmse else None,
        "model_beats_baseline_mae": bool(model_mae < baseline_mae),
        "warning": "Evaluate only on untouched, matured out-of-sample outcomes; skill is undefined when baseline error is zero.",
    }
