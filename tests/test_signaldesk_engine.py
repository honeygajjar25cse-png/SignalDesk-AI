import os
import tempfile
import unittest

import pandas as pd

from signaldesk_engine import (
    initialize_database, save_evidence, load_evidence,
    delete_evidence, clear_evidence, save_forecast, load_forecasts,
    screen_news_articles, calculate_return_metrics,
)

class SignalDeskEngineTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.previous_path = os.environ.get("SIGNALDESK_DB_PATH")
        os.environ["SIGNALDESK_DB_PATH"] = os.path.join(self.temp_dir.name, "test.db")
        initialize_database()

    def tearDown(self):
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

    def test_return_metrics_are_finite_and_drawdown_non_positive(self):
        metrics = calculate_return_metrics(pd.Series([100.0, 110.0, 105.0, 120.0, 115.0]))
        self.assertGreater(metrics["observations"], 0)
        self.assertLessEqual(metrics["max_drawdown"], 0)
        self.assertTrue(pd.notna(metrics["annualized_volatility"]))

    def test_clear_evidence(self):
        save_evidence({"claim": "A", "source_title": "B", "source_url": "https://example.com",
                       "passage": "C", "evidence_type": "Other", "status": "Not reviewed"})
        clear_evidence()
        self.assertEqual(load_evidence(), [])

if __name__ == "__main__":
    unittest.main()