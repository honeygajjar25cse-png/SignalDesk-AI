"""Tests for the independent validation intelligence engine."""
import unittest

import numpy as np
import pandas as pd

from signaldesk_validation import (
    audit_time_series,
    population_stability_index,
    score_regression_forecast,
    validate_chronological_split,
)


class ValidationIntelligenceTests(unittest.TestCase):
    def test_clean_time_series_passes_structural_audit(self):
        frame = pd.DataFrame({"date": ["2026-01-01", "2026-01-02", "2026-01-03"],
                              "symbol": ["A", "A", "A"], "close": [10.0, 11.0, 12.0]})
        result = audit_time_series(frame, date_column="date", value_column="close", entity_column="symbol")
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["duplicate_key_rows"], 0)

    def test_audit_flags_invalid_values_duplicate_keys_and_order(self):
        frame = pd.DataFrame({"date": ["2026-01-02", "2026-01-01", "2026-01-01"],
                              "close": [10.0, np.inf, 12.0]})
        result = audit_time_series(frame, date_column="date", value_column="close")
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        self.assertEqual(result["duplicate_key_rows"], 2)
        self.assertFalse(result["dates_monotonic"])
        self.assertTrue(result["issues"])

    def test_missing_column_and_bad_threshold_are_rejected(self):
        with self.assertRaises(ValueError):
            audit_time_series(pd.DataFrame({"date": []}), date_column="date", value_column="close")
        with self.assertRaises(ValueError):
            audit_time_series(pd.DataFrame({"date": [], "close": []}),
                              date_column="date", value_column="close", max_missing_fraction=2)

    def test_chronological_split_accepts_forward_only_dates(self):
        result = validate_chronological_split(["2026-01-01", "2026-01-02"], ["2026-01-03", "2026-01-04"])
        self.assertTrue(result["passed"])
        self.assertEqual(result["status"], "PASS")

    def test_chronological_split_rejects_overlap_and_empty(self):
        result = validate_chronological_split(["2026-01-01", "2026-01-03"], ["2026-01-02"])
        self.assertFalse(result["passed"])
        with self.assertRaises(ValueError):
            validate_chronological_split([], ["2026-01-02"])

    def test_psi_is_low_for_same_distribution_and_high_for_shift(self):
        reference, same, shifted = np.linspace(0, 1, 200), np.linspace(0, 1, 200), np.linspace(4, 5, 200)
        self.assertLess(population_stability_index(reference, same)["psi"], 0.1)
        self.assertEqual(population_stability_index(reference, shifted)["interpretation"], "HIGH")

    def test_psi_rejects_small_and_constant_samples(self):
        with self.assertRaises(ValueError):
            population_stability_index([1, 2, 3], [1, 2, 3])
        with self.assertRaises(ValueError):
            population_stability_index([1] * 30, [1] * 30)

    def test_forecast_skill_uses_matched_baseline_and_rejects_bad_inputs(self):
        result = score_regression_forecast([10, 20, 30], [11, 19, 31], [12, 22, 28])
        self.assertTrue(result["model_beats_baseline_mae"])
        self.assertGreater(result["mae_skill"], 0)
        with self.assertRaises(ValueError):
            score_regression_forecast([1, 2], [1], [1, 2])
        with self.assertRaises(ValueError):
            score_regression_forecast([1, float("nan")], [1, 2], [1, 2])


if __name__ == "__main__":
    unittest.main()
