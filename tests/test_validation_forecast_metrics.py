import unittest

import numpy as np

from input_validation import normalize_ticker_symbol
from forecast_metrics import calibration_summary, matured_training_indices


class InputValidationTests(unittest.TestCase):
    def test_accepts_common_exchange_and_index_symbol_formats(self):
        for value, expected in (
            (" reliance.ns ", "RELIANCE.NS"),
            ("^nsei", "^NSEI"),
            ("BRK-B", "BRK-B"),
            ("GC=F", "GC=F"),
            ("EURUSD=X", "EURUSD=X"),
        ):
            with self.subTest(value=value):
                self.assertEqual(normalize_ticker_symbol(value), expected)

    def test_rejects_markup_whitespace_and_oversized_symbols(self):
        for value in ("<script>alert(1)</script>", "AAPL;DROP", "A" * 25, "bad symbol"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    normalize_ticker_symbol(value)

    def test_rejects_non_text_values(self):
        for value in (None, 123, True, ["AAPL"], {"symbol": "AAPL"}):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    normalize_ticker_symbol(value)

    def test_rejects_empty_or_malformed_separators(self):
        for value in ("", "   ", "..", "AAPL..NS", "AAPL-"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    normalize_ticker_symbol(value)


class WalkForwardIndexTests(unittest.TestCase):
    def test_only_fully_matured_labels_are_included(self):
        positions = np.arange(0, 12)
        result = matured_training_indices(positions, prediction_position=10, horizon_days=3)
        # Strict rule: source_position + 3 must be less than 10.
        self.assertEqual(result.tolist(), [0, 1, 2, 3, 4, 5, 6])

    def test_training_window_is_capped_to_most_recent_rows(self):
        positions = np.arange(1000)
        result = matured_training_indices(positions, prediction_position=900, horizon_days=5, max_samples=40)
        self.assertEqual(len(result), 40)
        self.assertEqual(result[0], 855)
        self.assertEqual(result[-1], 894)

    def test_rejects_duplicate_positions_and_non_integer_arguments(self):
        with self.assertRaises(ValueError):
            matured_training_indices([1, 2, 2, 3], 10, 2)
        with self.assertRaises(ValueError):
            matured_training_indices([1, 2, 3], 10.5, 2)
        with self.assertRaises(ValueError):
            matured_training_indices([1, 2, 3], 10, True)
        with self.assertRaises(ValueError):
            matured_training_indices([1, 2, 3], 10, 2, 3.5)

    def test_rejects_unsorted_positions_and_invalid_arguments(self):
        with self.assertRaises(ValueError):
            matured_training_indices([1, 3, 2], 10, 2)
        with self.assertRaises(ValueError):
            matured_training_indices([1, 2], 10, 0)


class CalibrationSummaryTests(unittest.TestCase):
    def test_perfectly_calibrated_probability_bands_have_zero_error(self):
        probabilities = np.array([0.0, 0.0, 1.0, 1.0])
        outcomes = np.array([0, 0, 1, 1])
        result = calibration_summary(probabilities, outcomes, bins=5)
        self.assertAlmostEqual(result["expected_calibration_error"], 0.0)
        self.assertEqual(result["sample_count"], 4)
        self.assertEqual(len(result["bins"]), 2)

    def test_calibration_summary_rejects_invalid_values(self):
        with self.assertRaises(ValueError):
            calibration_summary([0.1, float("nan")], [0, 1])
        with self.assertRaises(ValueError):
            calibration_summary([0.1], [2])
        with self.assertRaises(ValueError):
            calibration_summary([], [])
        with self.assertRaises(ValueError):
            calibration_summary([0.2], [1], bins=2.5)
        with self.assertRaises(ValueError):
            calibration_summary([0.2], [1], bins=True)
        with self.assertRaises(ValueError):
            calibration_summary([0.2], [1], bins=1)


if __name__ == "__main__":
    unittest.main()
