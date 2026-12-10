import os
import tempfile
import unittest

import pandas as pd

from signaldesk_reports import generate_research_pdf

from signaldesk_engine import (
    initialize_database, save_evidence, load_evidence,
    delete_evidence, clear_evidence, save_forecast, load_forecasts,
    screen_news_articles, calculate_return_metrics,
    load_portfolio, save_portfolio, is_valid_source_url, is_valid_ticker,
    set_database_namespace, database_path,
)

class SignalDeskEngineTests(unittest.TestCase):
    def setUp(self):
        set_database_namespace(None)
        self.temp_dir = tempfile.TemporaryDirectory()
        self.previous_path = os.environ.get("SIGNALDESK_DB_PATH")
        os.environ["SIGNALDESK_DB_PATH"] = os.path.join(self.temp_dir.name, "test.db")
        initialize_database()

    def tearDown(self):
        set_database_namespace(None)
        if self.previous_path is None:
            os.environ.pop("SIGNALDESK_DB_PATH", None)
        else:
            os.environ["SIGNALDESK_DB_PATH"] = self.previous_path
        self.temp_dir.cleanup()

    def test_evidence_crud(self):
        record_id = save_evidence({
            "claim": "Revenue increased", "source_title": "Annual report",
            "source_url": "https://example.com/report",
            "passage": "Revenue increased year over year.",
            "evidence_type": "Company filing", "status": "Supports the claim",
        })
        records = load_evidence()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["id"], record_id)
        delete_evidence(record_id)
        self.assertEqual(load_evidence(), [])

    def test_forecast_history_round_trip(self):
        record_id = save_forecast(
            "RELIANCE.NS", "4 Weeks", "UNCERTAIN", 0.51, 1200.0,
            {"accuracy": 0.54, "brier_score": 0.24, "baseline_brier": 0.25,
             "test_count": 80, "base_rate": 0.5},
        )
        history = load_forecasts()
        self.assertEqual(len(history), 1)
        self.assertEqual(history.iloc[0]["id"], record_id)
        self.assertEqual(history.iloc[0]["symbol"], "RELIANCE.NS")

    def test_news_screen_flags_promotion_and_near_duplicate(self):
        articles = [
            {"title": "Guaranteed profit: this stock will explode", "source": "Publisher A", "link": "https://a.example/story"},
            {"title": "Guaranteed profit: this stock will explode!", "source": "Publisher B", "link": "https://b.example/story"},
        ]
        reviewed, summary = screen_news_articles(articles)
        self.assertEqual(summary["articles_scanned"], 2)
        self.assertEqual(summary["unique_domains"], 2)
        self.assertTrue(reviewed[0]["flags"])
        self.assertTrue(any("Near-duplicate" in flag for flag in reviewed[1]["flags"]))

    def test_news_screen_detects_publication_burst_and_source_concentration(self):
        articles = [
            {"title": f"Company update {i}", "source": "Publisher A",
             "link": f"https://publisher-a.example/story-{i}",
             "published": f"Thu, 10 Dec 2026 {10+i:02d}:00:00 +0000"}
            for i in range(4)
        ]
        reviewed, summary = screen_news_articles(articles)
        self.assertTrue(summary["publication_burst_detected"])
        self.assertEqual(summary["max_24h_publication_cluster"], 4)
        self.assertEqual(summary["top_domain_share"], 1.0)
        self.assertTrue(any("Publication burst" in flag for flag in reviewed[0]["flags"]))

    def test_research_pdf_is_generated(self):
        pdf = generate_research_pdf(
            "TCS.NS",
            {"latest_close": 3500.0, "technical_view": "Positive technical trend"},
            [{"title": "Company results", "source": "Publisher",
              "published": "10 Dec 2026", "link": "https://example.com/results"}],
            [],
            {},
        )
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 1000)

    def test_return_metrics_are_finite_and_drawdown_non_positive(self):
        metrics = calculate_return_metrics(pd.Series([100.0, 110.0, 105.0, 120.0, 115.0]))
        self.assertGreater(metrics["observations"], 0)
        self.assertAlmostEqual(metrics["max_drawdown"], -0.0454545454, places=6)
        self.assertTrue(pd.notna(metrics["annualized_volatility"]))

    def test_paper_portfolio_persists(self):
        default = load_portfolio()
        self.assertEqual(default["cash"], 1_000_000.0)
        state = {
            "cash": 875_000.0,
            "positions": {"TCS.NS": {"quantity": 5, "average_price": 2500.0}},
            "transactions": [{"Action": "BUY", "Symbol": "TCS.NS", "Quantity": 5}],
        }
        save_portfolio(state["cash"], state["positions"], state["transactions"])
        self.assertEqual(load_portfolio(), state)


    def test_database_records_are_isolated_between_browser_sessions(self):
        record = {
            "claim": "Private session A claim", "source_title": "Source A",
            "source_url": "https://example.com/a", "passage": "Evidence A",
            "evidence_type": "Filing", "status": "Matched",
        }
        set_database_namespace("opaque-session-a")
        initialize_database()
        path_a = database_path()
        save_evidence(record)
        save_portfolio(900_000.0, {"AAA": {"quantity": 1}}, [])

        set_database_namespace("opaque-session-b")
        initialize_database()
        path_b = database_path()
        self.assertNotEqual(path_a, path_b)
        self.assertEqual(load_evidence(), [])
        self.assertEqual(load_portfolio()["cash"], 1_000_000.0)

        set_database_namespace("opaque-session-a")
        self.assertEqual(len(load_evidence()), 1)
        self.assertEqual(load_evidence()[0]["claim"], "Private session A claim")
        self.assertEqual(load_portfolio()["cash"], 900_000.0)

    def test_database_namespace_rejects_empty_values(self):
        with self.assertRaises(ValueError):
            set_database_namespace("   ")

    def test_ticker_validation(self):
        for symbol in ("RELIANCE.NS", "TCS.NS", "^NSEI", "BRK-B", "ES=F"):
            self.assertTrue(is_valid_ticker(symbol))
        for symbol in ("", "RELIANCE/NS", "<script>", "TOO-LONG-" + "X" * 30):
            self.assertFalse(is_valid_ticker(symbol))

    def test_source_url_validation(self):
        self.assertTrue(is_valid_source_url("https://example.com/report"))
        self.assertTrue(is_valid_source_url("http://example.com"))
        self.assertFalse(is_valid_source_url("javascript:alert(1)"))
        self.assertFalse(is_valid_source_url("https:///missing-host"))

    def test_clear_evidence(self):
        save_evidence({"claim": "A", "source_title": "B", "source_url": "https://example.com",
                       "passage": "C", "evidence_type": "Other", "status": "Not reviewed"})
        clear_evidence()
        self.assertEqual(load_evidence(), [])

if __name__ == "__main__":
    unittest.main()