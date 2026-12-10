"""Unit tests for market-data normalization and bounded provider adapters."""
import unittest
from unittest.mock import Mock, patch

import pandas as pd

from market_data import (
    calculate_market_quote,
    extract_chart_history,
    fetch_history_data,
    fetch_market_quote_batch,
    is_valid_optional_symbol,
    normalize_news_entries,
)


class MarketQuoteTests(unittest.TestCase):
    def test_calculates_latest_price_change_and_percentage(self):
        history = pd.DataFrame({"Close": [100.0, 110.0]})
        self.assertEqual(calculate_market_quote(history), (110.0, 10.0, 10.0))

    def test_handles_missing_invalid_and_zero_previous_prices(self):
        self.assertEqual(calculate_market_quote(pd.DataFrame()), (None, None, None))
        self.assertEqual(calculate_market_quote(pd.DataFrame({"Open": [1, 2]})), (None, None, None))
        self.assertEqual(calculate_market_quote(pd.DataFrame({"Close": [100]})), (None, None, None))
        self.assertEqual(calculate_market_quote(pd.DataFrame({"Close": [0, 10]})), (10.0, None, None))
        self.assertEqual(calculate_market_quote(pd.DataFrame({"Close": [float("nan"), 10]})), (None, None, None))

    def test_extracts_close_only_chart_history(self):
        history = pd.DataFrame({"Close": [100.0, None], "Volume": [10, 20]})
        result = extract_chart_history(history)
        self.assertEqual(list(result.columns), ["Close"])
        self.assertEqual(result["Close"].tolist(), [100.0])
        self.assertTrue(extract_chart_history(pd.DataFrame()).empty)


class MarketProviderTests(unittest.TestCase):
    @patch("market_data.yf.Ticker")
    def test_history_fetch_normalizes_ticker_and_passes_arguments(self, ticker_factory):
        ticker = ticker_factory.return_value
        expected = pd.DataFrame({"Close": [100.0]})
        ticker.history.return_value = expected
        result = fetch_history_data(" reliance.ns ", period="1mo", auto_adjust=True)
        self.assertTrue(result.equals(expected))
        ticker_factory.assert_called_once_with("RELIANCE.NS")
        ticker.history.assert_called_once_with(auto_adjust=True, period="1mo")

    @patch("market_data.yf.Ticker", side_effect=RuntimeError("provider down"))
    def test_history_fetch_returns_empty_frame_on_provider_error(self, _ticker_factory):
        self.assertTrue(fetch_history_data("ABC").empty)

    @patch("market_data.yf.Ticker")
    def test_history_fetch_rejects_invalid_symbol_before_provider_call(self, ticker_factory):
        self.assertTrue(fetch_history_data("ABC;DROP").empty)
        ticker_factory.assert_not_called()

    def test_batch_deduplicates_valid_symbols_and_caps_size(self):
        getter = Mock(side_effect=lambda symbol: (float(len(symbol)), 0.0, 0.0))
        symbols = ["reliance.ns", "RELIANCE.NS", "TCS.NS", "AAPL;DROP"] + [
            f"SYM{i:02d}" for i in range(30)
        ]
        result = fetch_market_quote_batch(symbols, getter)
        self.assertEqual(len(result), 25)
        self.assertIn("RELIANCE.NS", result)
        self.assertIn("TCS.NS", result)
        self.assertNotIn("AAPL;DROP", result)
        self.assertEqual(getter.call_count, 25)

    def test_empty_batch_does_not_call_quote_getter(self):
        getter = Mock()
        self.assertEqual(fetch_market_quote_batch(["bad symbol", "<script>"], getter), {})
        getter.assert_not_called()

    def test_optional_symbol_accepts_empty_and_rejects_invalid_values(self):
        self.assertTrue(is_valid_optional_symbol(""))
        self.assertTrue(is_valid_optional_symbol(None))
        self.assertTrue(is_valid_optional_symbol("TCS.NS"))
        self.assertFalse(is_valid_optional_symbol("AAPL;DROP"))


class NewsNormalizationTests(unittest.TestCase):
    @patch("market_data.urllib.request.urlopen")
    def test_fetch_news_parses_bounded_rss_response(self, urlopen):
        from market_data import fetch_news_entries
        rss = b'''<?xml version="1.0"?><rss version="2.0"><channel><title>News</title><item><title>Revenue grows</title><link>https://example.com/story</link><source>Example News</source></item></channel></rss>'''
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = rss
        result = fetch_news_entries("ABC", limit=5)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["title"], "Revenue grows")
        urlopen.assert_called_once()

    @patch("market_data.urllib.request.urlopen")
    def test_fetch_news_rejects_oversized_rss_payload(self, urlopen):
        from market_data import NEWS_MAX_RESPONSE_BYTES, fetch_news_entries
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = b"x" * (NEWS_MAX_RESPONSE_BYTES + 1)
        self.assertEqual(fetch_news_entries("ABC"), [])

    def test_news_entries_are_bounded_and_have_stable_fields(self):
        entries = [
            {"title": "Story one", "link": "https://example.com/1", "source": {"title": "Publisher"}},
            {"title": "Story two"},
            {"title": "Story three"},
        ]
        result = normalize_news_entries(entries, limit=2)
        self.assertEqual(len(result), 2)
        self.assertEqual(
            result[0],
            {
                "title": "Story one",
                "link": "https://example.com/1",
                "published": "Date unavailable",
                "source": {"title": "Publisher"},
            },
        )

    def test_news_entry_limits_are_clamped_and_bad_entries_skipped(self):
        entries = [{"title": "A" * 600}, "invalid", {"title": "B"}]
        result = normalize_news_entries(entries, limit=500)
        self.assertEqual(len(result), 2)
        self.assertEqual(len(result[0]["title"]), 500)
        self.assertEqual(normalize_news_entries(entries, limit="bad")[0]["title"], "A" * 500)


if __name__ == "__main__":
    unittest.main()
