"""Unit tests for the isolated forecast model and its failure boundaries."""
import unittest

import numpy as np
import pandas as pd

from forecast_model import (
    fit_direction_model,
    make_forecast_features,
    predict_direction_probability,
    run_walk_forward_forecast,
)


class ForecastFeatureTests(unittest.TestCase):
    def test_feature_columns_and_warmup_missing_values(self):
        close = pd.Series(np.linspace(100, 160, 100), index=pd.date_range("2025-01-01", periods=100))
        features = make_forecast_features(close)
        self.assertEqual(
            list(features.columns),
            ["momentum_5", "momentum_20", "momentum_60", "volatility_20", "sma_gap"],
        )
        self.assertTrue(features.iloc[:60].isna().any(axis=None))
        self.assertTrue(np.isfinite(features.iloc[-1].to_numpy()).all())

    def test_rejects_nonpositive_nonfinite_and_nonchronological_prices(self):
        index = pd.date_range("2025-01-01", periods=70)
        for values in (
            np.r_[np.ones(69) * 100, 0],
            np.r_[np.ones(69) * 100, np.inf],
        ):
            with self.subTest(last=values[-1]):
                with self.assertRaises(ValueError):
                    make_forecast_features(pd.Series(values, index=index))
        with self.assertRaises(ValueError):
            make_forecast_features(pd.Series(np.ones(70) * 100, index=index[::-1]))
        with self.assertRaises(ValueError):
            make_forecast_features([100, 101, 102])


class LogisticModelTests(unittest.TestCase):
    def test_fit_and_predict_returns_a_bounded_probability(self):
        x = np.array([[0.0, 1.0], [1.0, 0.0], [2.0, 1.0], [3.0, 0.0]])
        y = np.array([0.0, 0.0, 1.0, 1.0])
        model = fit_direction_model(x, y, steps=100)
        probability = predict_direction_probability(model, np.array([2.5, 0.5]))
        self.assertGreaterEqual(probability, 0.0)
        self.assertLessEqual(probability, 1.0)

    def test_rejects_invalid_training_shapes_labels_and_steps(self):
        with self.assertRaises(ValueError):
            fit_direction_model([[1, 2]], [0, 1])
        with self.assertRaises(ValueError):
            fit_direction_model([[1, np.nan]], [0])
        with self.assertRaises(ValueError):
            fit_direction_model([[1, 2]], [2])
        with self.assertRaises(ValueError):
            fit_direction_model([[1, 2]], [1], steps=0)

    def test_rejects_prediction_rows_with_wrong_shape_or_nonfinite_values(self):
        model = fit_direction_model([[1, 2], [2, 3]], [0, 1], steps=10)
        with self.assertRaises(ValueError):
            predict_direction_probability(model, [1])
        with self.assertRaises(ValueError):
            predict_direction_probability(model, [1, np.inf])


class WalkForwardForecastTests(unittest.TestCase):
    def test_walk_forward_returns_finite_scores_and_does_not_label_unmatured_tail(self):
        rng = np.random.default_rng(42)
        returns = rng.normal(0.0005, 0.012, 320)
        prices = 100 * np.cumprod(1 + returns)
        close = pd.Series(prices, index=pd.date_range("2024-01-01", periods=len(prices)))
        result = run_walk_forward_forecast(close, horizon_days=5)
        self.assertTrue(np.isfinite(result["probability_up"]))
        self.assertGreaterEqual(result["probability_up"], 0.0)
        self.assertLessEqual(result["probability_up"], 1.0)
        self.assertTrue(np.isfinite(result["brier_score"]))
        self.assertTrue(np.isfinite(result["baseline_brier"]))
        self.assertGreaterEqual(result["test_count"], 20)
        self.assertEqual(len(result["probabilities"]), result["test_count"])
        self.assertEqual(len(result["outcomes"]), result["test_count"])

    def test_rejects_non_integer_horizon_and_short_history(self):
        close = pd.Series(np.linspace(100, 120, 100), index=pd.date_range("2025-01-01", periods=100))
        with self.assertRaises(ValueError):
            run_walk_forward_forecast(close, horizon_days=2.5)
        with self.assertRaises(ValueError):
            run_walk_forward_forecast(close, horizon_days=5)


if __name__ == "__main__":
    unittest.main()
