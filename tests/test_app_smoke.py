"""Streamlit competition-mode startup smoke test."""
import os
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


class CompetitionAppSmokeTests(unittest.TestCase):
    def test_full_research_desk_is_available_by_default(self):
        previous = os.environ.pop("SIGNALDESK_COMPETITION_MODE", None)
        try:
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
            self.assertEqual(len(app.exception), 0, str(app.exception))
            self.assertEqual(app.session_state["active_page"], "Dashboard")
            options = app.radio[0].options
            for page in ("Dashboard", "AI Research", "Agent Debate", "Forecast Centre",
                         "Forecast History", "Dataset Lab", "News Verification",
                         "Evidence Centre", "Paper Portfolio", "Risk Manager", "Competition Desk"):
                self.assertIn(page, options)
        finally:
            if previous is not None:
                os.environ["SIGNALDESK_COMPETITION_MODE"] = previous

    def test_competition_only_mode_can_be_enabled_explicitly(self):
        previous = os.environ.get("SIGNALDESK_COMPETITION_MODE")
        os.environ["SIGNALDESK_COMPETITION_MODE"] = "true"
        try:
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
            self.assertEqual(len(app.exception), 0, str(app.exception))
            self.assertEqual(app.session_state["active_page"], "Competition Desk")
            self.assertEqual(app.radio[0].options, ["Competition Desk"])
        finally:
            if previous is None:
                os.environ.pop("SIGNALDESK_COMPETITION_MODE", None)
            else:
                os.environ["SIGNALDESK_COMPETITION_MODE"] = previous

    def test_competition_desk_loads_labelled_synthetic_judge_demo(self):
        previous = os.environ.get("SIGNALDESK_COMPETITION_MODE")
        os.environ["SIGNALDESK_COMPETITION_MODE"] = "true"
        try:
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=45).run()
            self.assertEqual(len(app.exception), 0, str(app.exception))
            button = next(item for item in app.button if item.label == "Load interactive synthetic judge demo")
            button.click().run()
            self.assertEqual(len(app.exception), 0, str(app.exception))
            self.assertTrue(app.session_state["competition_demo_mode"])
            self.assertEqual(app.session_state["competition_profile"]["company_count"], 50)
            self.assertEqual(len(app.session_state["competition_documents"]), 3)
            self.assertEqual(len(app.session_state["competition_feed_items"]), 4)
            self.assertIn("competition_forecast", app.session_state)
            self.assertIn("competition_walk_forward", app.session_state)
            self.assertEqual(app.session_state["competition_citation_result"][0]["citation_status"], "QUOTE_MATCHED")
            self.assertEqual(app.session_state["competition_manipulation_metrics"]["cases"], 4)
            self.assertEqual(app.session_state["competition_manipulation_metrics"]["true_positive"], 2)
            self.assertEqual(app.session_state["competition_manipulation_metrics"]["false_positive"], 1)
            self.assertEqual(app.session_state["competition_manipulation_metrics"]["true_negative"], 1)
            self.assertEqual(app.session_state["competition_manipulation_metrics"]["false_negative"], 0)
            self.assertEqual(app.session_state["competition_debate_mode"], "Deterministic offline fallback")
            self.assertTrue(all(app.session_state["competition_debate"].get(role) for role in ("bull", "bear", "neutral", "judge")))
            self.assertTrue(app.session_state["competition_demo_mode"])
        finally:
            if previous is None:
                os.environ.pop("SIGNALDESK_COMPETITION_MODE", None)
            else:
                os.environ["SIGNALDESK_COMPETITION_MODE"] = previous

    def test_competition_desk_starts_without_external_market_calls(self):
        previous = os.environ.get("SIGNALDESK_COMPETITION_MODE")
        os.environ["SIGNALDESK_COMPETITION_MODE"] = "true"
        try:
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
            self.assertEqual(len(app.exception), 0, str(app.exception))
        finally:
            if previous is None:
                os.environ.pop("SIGNALDESK_COMPETITION_MODE", None)
            else:
                os.environ["SIGNALDESK_COMPETITION_MODE"] = previous


if __name__ == "__main__":
    unittest.main()
