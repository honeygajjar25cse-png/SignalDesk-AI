"""Regression checks for the app's bounded performance optimizations."""
from pathlib import Path
import unittest


APP_PATH = Path(__file__).resolve().parents[1] / "app.py"
README_PATH = Path(__file__).resolve().parents[1] / "README.md"


class PerformanceContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = APP_PATH.read_text(encoding="utf-8")
        cls.readme = README_PATH.read_text(encoding="utf-8")

    def test_dashboard_quote_batch_is_cached_and_bounded(self):
        self.assertIn(
            "@st.cache_data(ttl=300, show_spinner=False)\ndef get_market_quote_batch",
            self.app,
        )
        market_source = (APP_PATH.parent / "market_data.py").read_text(encoding="utf-8")
        self.assertIn("MAX_QUOTE_BATCH = 25", market_source)
        self.assertIn("MAX_QUOTE_WORKERS = 4", market_source)
        self.assertIn("ThreadPoolExecutor(max_workers=worker_count)", market_source)

    def test_dashboard_deduplicates_index_and_watchlist_symbols(self):
        self.assertIn(
            "dashboard_symbols = tuple(dict.fromkeys(",
            self.app,
        )
        self.assertIn("dashboard_quotes.get(item[1]", self.app)
        self.assertIn("dashboard_quotes.get(", self.app)

    def test_walk_forward_forecast_is_cached_for_identical_inputs(self):
        self.assertIn(
            "@st.cache_data(ttl=3600, show_spinner=False)\ndef run_walk_forward_forecast",
            self.app,
        )

    def test_walk_forward_forecast_uses_searchsorted_matured_training_rows(self):
        model_source = (APP_PATH.parent / "forecast_model.py").read_text(encoding="utf-8")
        metrics_source = (APP_PATH.parent / "forecast_metrics.py").read_text(encoding="utf-8")
        self.assertIn("matured_training_indices(", model_source)
        self.assertIn("np.searchsorted(positions", metrics_source)
        self.assertNotIn("train_mask = original_positions + horizon_days", model_source)

    def test_walk_forward_forecast_uses_precomputed_position_lookup(self):
        model_source = (APP_PATH.parent / "forecast_model.py").read_text(encoding="utf-8")
        self.assertIn("position_to_row = {", model_source)
        self.assertIn("row = position_to_row.get(position)", model_source)
        self.assertNotIn("np.where(original_positions == position)", model_source)
        self.assertIn("latest_features = features.iloc[-1]", model_source)

    def test_forecast_calibration_diagnostic_is_visible(self):
        self.assertIn("calibration_summary(", self.app)
        self.assertIn("Calibration error (ECE)", self.app)
        self.assertIn("calibration_table", self.app)

    def test_readme_documents_performance_tradeoffs(self):
        self.assertIn("maximum of four workers", self.readme)
        self.assertIn("cached for one hour", self.readme)
        self.assertIn("up to one hour", self.readme)


if __name__ == "__main__":
    unittest.main()
