"""Tests for the Dataset Lab's CSV profiling and normalization."""
import unittest

import pandas as pd

from signaldesk_data import infer_columns, profile_dataset, prepare_market_dataset


class SignalDeskDatasetTests(unittest.TestCase):
    def test_infers_common_finance_columns(self):
        inferred = infer_columns(["Trade Date", "Ticker Symbol", "Adj Close", "Volume"])
        self.assertEqual(inferred["date"], "Trade Date")
        self.assertEqual(inferred["symbol"], "Ticker Symbol")
        self.assertEqual(inferred["close"], "Adj Close")

    def test_profile_reports_missing_duplicates_and_date_range(self):
        frame = pd.DataFrame({
            "Date": ["2026-01-01", "2026-01-01", "2026-01-03"],
            "Symbol": ["ABC", "ABC", "XYZ"],
            "Close": [10.0, None, 12.0],
        })
        profile = profile_dataset(frame)
        self.assertEqual(profile["rows"], 3)
        self.assertEqual(profile["duplicate_rows"], 0)
        self.assertEqual(profile["missing_cells"], 1)
        self.assertEqual(profile["symbol_count"], 2)
        self.assertEqual(profile["date_range"]["start"], "2026-01-01")

    def test_normalizes_prices_and_removes_invalid_and_duplicate_rows(self):
        frame = pd.DataFrame({
            "Date": ["2026-01-01", "2026-01-01", "bad-date", "2026-01-02"],
            "Ticker": ["ABC", "ABC", "ABC", "XYZ"],
            "Close": [10.0, 11.0, 12.0, -2.0],
        })
        normalized, quality = prepare_market_dataset(
            frame, "Date", "Close", "Ticker", "ABC"
        )
        self.assertEqual(len(normalized), 1)
        self.assertEqual(normalized.iloc[0]["Close"], 11.0)
        self.assertEqual(quality["invalid_dates"], 1)
        self.assertEqual(quality["duplicates_removed"], 1)
        self.assertEqual(quality["valid_rows"], 1)

    def test_missing_required_column_raises(self):
        with self.assertRaises(ValueError):
            prepare_market_dataset(pd.DataFrame({"Date": []}), "Date", "Close")


if __name__ == "__main__":
    unittest.main()
