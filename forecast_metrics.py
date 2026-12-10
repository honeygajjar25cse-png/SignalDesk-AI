"""Pure helpers for leakage-safe walk-forward training and calibration diagnostics."""
from __future__ import annotations

from numbers import Integral
from typing import Any

import numpy as np


def matured_training_indices(
    original_positions: Any,
    prediction_position: int,
    horizon_days: int,
    max_samples: int = 400,
) -> np.ndarray:
    """Return only rows whose full forward label matured before prediction.

    Input positions must be sorted, unique integers in chronological order.
    searchsorted avoids rebuilding a full boolean mask for every prediction.
    """
    raw_positions = np.asarray(original_positions)
    if raw_positions.ndim != 1:
        raise ValueError("original_positions must be a sorted one-dimensional sequence.")
    if raw_positions.size and (
        not np.issubdtype(raw_positions.dtype, np.integer)
        or np.issubdtype(raw_positions.dtype, np.bool_)
    ):
        raise ValueError("original_positions must contain integers.")
    positions = raw_positions.astype(np.int64, copy=False)
    if len(positions) > 1 and np.any(np.diff(positions) <= 0):
        raise ValueError("original_positions must be strictly increasing.")
    integer_arguments = {
        "prediction_position": prediction_position,
        "horizon_days": horizon_days,
        "max_samples": max_samples,
    }
    if any(
        isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral)
        for value in integer_arguments.values()
    ):
        raise ValueError("prediction_position, horizon_days and max_samples must be integers.")
    if prediction_position < 0 or horizon_days < 1 or max_samples < 1:
        raise ValueError("prediction_position, horizon_days and max_samples must be positive.")
    # Strict inequality matches: source_position + horizon_days < prediction_position.
    stop = int(np.searchsorted(positions, prediction_position - horizon_days, side="left"))
    start = max(0, stop - max_samples)
    return np.arange(start, stop, dtype=int)


def calibration_summary(
    probabilities: Any,
    outcomes: Any,
    bins: int = 5,
) -> dict[str, Any]:
    """Return equal-width reliability bins and expected calibration error."""
    if isinstance(bins, (bool, np.bool_)) or not isinstance(bins, Integral):
        raise ValueError("bins must be an integer between 2 and 20.")
    if not 2 <= bins <= 20:
        raise ValueError("bins must be between 2 and 20.")
    probability_values = np.asarray(probabilities, dtype=float)
    outcome_values = np.asarray(outcomes, dtype=float)
    if probability_values.ndim != 1 or outcome_values.ndim != 1:
        raise ValueError("Probabilities and outcomes must be one-dimensional.")
    if len(probability_values) == 0 or len(probability_values) != len(outcome_values):
        raise ValueError("Probabilities and outcomes must have the same non-zero length.")
    if not np.all(np.isfinite(probability_values)) or np.any((probability_values < 0) | (probability_values > 1)):
        raise ValueError("Probabilities must be finite values between 0 and 1.")
    if not np.all(np.isfinite(outcome_values)) or np.any(~np.isin(outcome_values, [0.0, 1.0])):
        raise ValueError("Outcomes must contain only finite 0/1 values.")

    edges = np.linspace(0.0, 1.0, bins + 1)
    bin_ids = np.minimum(np.digitize(probability_values, edges[1:-1], right=False), bins - 1)
    rows = []
    weighted_error = 0.0
    for index in range(bins):
        mask = bin_ids == index
        count = int(mask.sum())
        if not count:
            continue
        mean_predicted = float(probability_values[mask].mean())
        observed_rate = float(outcome_values[mask].mean())
        gap = abs(mean_predicted - observed_rate)
        weighted_error += (count / len(probability_values)) * gap
        rows.append({
            "Probability band": f"{edges[index]:.0%}–{edges[index + 1]:.0%}",
            "Forecasts": count,
            "Mean predicted": mean_predicted,
            "Observed up rate": observed_rate,
            "Absolute gap": gap,
        })

    return {
        "expected_calibration_error": float(weighted_error),
        "bins": rows,
        "sample_count": int(len(probability_values)),
        "interpretation": (
            "Lower is better. This sample-based summary can be noisy, especially "
            "when bins contain few forecasts; it is not proof of future calibration."
        ),
    }
