"""Pure, testable price-feature and walk-forward forecast calculations."""
from __future__ import annotations

from numbers import Integral
from typing import Any

import numpy as np
import pandas as pd

from forecast_metrics import matured_training_indices


FEATURE_COLUMNS = (
    "momentum_5",
    "momentum_20",
    "momentum_60",
    "volatility_20",
    "sma_gap",
)


def _positive_integer(value: Any, field_name: str) -> int:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral) or value < 1:
        raise ValueError(f"{field_name} must be a positive integer.")
    return int(value)


def _clean_close_series(close: Any) -> pd.Series:
    if not isinstance(close, pd.Series):
        raise ValueError("Historical close prices must be supplied as a pandas Series.")
    try:
        prices = close.astype(float).dropna()
    except (TypeError, ValueError) as exc:
        raise ValueError("Historical close prices must be numeric.") from exc
    if prices.empty or not np.all(np.isfinite(prices.to_numpy(dtype=float))):
        raise ValueError("Historical close prices must contain finite observations.")
    if (prices <= 0).any():
        raise ValueError("Historical close prices must be greater than zero.")
    if not prices.index.is_unique or not prices.index.is_monotonic_increasing:
        raise ValueError("Historical close prices must have a unique chronological index.")
    return prices


def make_forecast_features(close: pd.Series) -> pd.DataFrame:
    """Create features using prices available on each prediction date only."""
    prices = _clean_close_series(close)
    returns = prices.pct_change()
    features = pd.DataFrame(index=prices.index)
    features["momentum_5"] = prices.pct_change(5)
    features["momentum_20"] = prices.pct_change(20)
    features["momentum_60"] = prices.pct_change(60)
    features["volatility_20"] = returns.rolling(20).std()
    sma20 = prices.rolling(20).mean()
    sma50 = prices.rolling(50).mean()
    features["sma_gap"] = (sma20 / sma50) - 1
    return features.replace([np.inf, -np.inf], np.nan)


def fit_direction_model(x_train: Any, y_train: Any, steps: int = 350) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fit a small regularized logistic model using NumPy gradient descent."""
    step_count = _positive_integer(steps, "steps")
    features = np.asarray(x_train, dtype=float)
    labels = np.asarray(y_train, dtype=float)
    if features.ndim != 2 or labels.ndim != 1 or len(features) != len(labels) or not len(labels):
        raise ValueError("Training features and labels must have matching non-empty dimensions.")
    if not np.all(np.isfinite(features)) or not np.all(np.isfinite(labels)):
        raise ValueError("Training data must contain only finite values.")
    if not np.all(np.isin(labels, [0.0, 1.0])):
        raise ValueError("Training labels must contain only 0/1 values.")

    means = features.mean(axis=0)
    scales = features.std(axis=0)
    scales = np.where(scales < 1e-8, 1.0, scales)
    scaled = (features - means) / scales
    design = np.column_stack([np.ones(len(scaled)), scaled])
    weights = np.zeros(design.shape[1], dtype=float)
    for _ in range(step_count):
        logits = np.clip(design @ weights, -25, 25)
        probabilities = 1.0 / (1.0 + np.exp(-logits))
        gradient = (design.T @ (probabilities - labels)) / len(labels)
        gradient[1:] += 0.02 * weights[1:]
        weights -= 0.08 * gradient
    return means, scales, weights


def predict_direction_probability(
    model: tuple[np.ndarray, np.ndarray, np.ndarray],
    x_row: Any,
) -> float:
    """Return a finite probability for one feature row."""
    means, scales, weights = model
    row = np.asarray(x_row, dtype=float)
    if row.ndim != 1 or row.shape[0] != means.shape[0]:
        raise ValueError("Prediction row must match the trained feature count.")
    if not np.all(np.isfinite(row)):
        raise ValueError("Prediction features must contain only finite values.")
    if scales.shape != means.shape or weights.shape != (means.shape[0] + 1,):
        raise ValueError("The supplied model has inconsistent parameter dimensions.")
    scaled = (row - means) / scales
    design = np.concatenate([[1.0], scaled])
    logit = float(np.clip(design @ weights, -25, 25))
    return float(1.0 / (1.0 + np.exp(-logit)))


def run_walk_forward_forecast(close: pd.Series, horizon_days: int) -> dict[str, Any]:
    """Evaluate chronological forecasts without using labels that have not matured."""
    horizon = _positive_integer(horizon_days, "horizon_days")
    prices = _clean_close_series(close)
    features = make_forecast_features(prices)
    forward_returns = prices.shift(-horizon) / prices - 1.0
    labels = (forward_returns > 0).where(forward_returns.notna())

    data = features.copy()
    data["label"] = labels
    # Drop rows without a realized forward return as well as incomplete features.
    data = data.dropna(subset=[*FEATURE_COLUMNS, "label"])
    if len(data) < 180:
        raise ValueError("At least 180 usable historical observations are required.")

    x_all = data[list(FEATURE_COLUMNS)].to_numpy(dtype=float)
    y_all = data["label"].to_numpy(dtype=float)
    original_positions = prices.index.get_indexer(data.index)
    test_start = max(130, len(prices) - 140)
    position_to_row = {
        int(position): row_index
        for row_index, position in enumerate(original_positions)
    }
    test_probabilities = []
    baseline_probabilities = []
    test_outcomes = []

    for position in range(test_start, len(prices) - horizon):
        train_indices = matured_training_indices(
            original_positions, position, horizon, max_samples=400
        )
        if len(train_indices) < 80:
            continue
        model = fit_direction_model(x_all[train_indices], y_all[train_indices])
        row = position_to_row.get(position)
        if row is None:
            continue
        probability = predict_direction_probability(model, x_all[row])
        actual_return = float(forward_returns.iloc[position])
        if not np.isfinite(actual_return):
            continue
        test_probabilities.append(probability)
        baseline_probabilities.append(float(np.mean(y_all[train_indices])))
        test_outcomes.append(1.0 if actual_return > 0 else 0.0)

    if len(test_probabilities) < 20:
        raise ValueError("Not enough out-of-sample predictions for a meaningful score.")

    probabilities = np.asarray(test_probabilities, dtype=float)
    outcomes = np.asarray(test_outcomes, dtype=float)
    baseline = np.asarray(baseline_probabilities, dtype=float)
    brier_score = float(np.mean((probabilities - outcomes) ** 2))
    accuracy = float(np.mean((probabilities >= 0.5) == (outcomes == 1)))
    base_rate = float(np.mean(outcomes))
    baseline_brier = float(np.mean((baseline - outcomes) ** 2))

    matured_indices = matured_training_indices(
        original_positions, len(prices), horizon, max_samples=400
    )
    if len(matured_indices) < 80:
        raise ValueError("Not enough matured historical examples for today's forecast.")
    final_model = fit_direction_model(x_all[matured_indices], y_all[matured_indices])
    latest_features = features.iloc[-1].to_numpy(dtype=float)
    latest_probability = predict_direction_probability(final_model, latest_features)

    return {
        "probability_up": latest_probability,
        "brier_score": brier_score,
        "baseline_brier": baseline_brier,
        "accuracy": accuracy,
        "test_count": len(outcomes),
        "base_rate": base_rate,
        "probabilities": probabilities,
        "outcomes": outcomes,
    }
