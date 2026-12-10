"""Streamlit competition-mode startup smoke test."""
import os
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


class CompetitionAppSmokeTests(unittest.TestCase):
    def test_full_research_desk_is_available_by_default(self):
        previous = os.environ.get("SIGNALDESK_COMPETITION_MODE")
        os.environ["SIGNALDESK_COMPETITION_MODE"] = "false"
        try:
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
            self.assertEqual(len(app.exception), 0, str(app.exception))
            options = app.radio[0].options
            for page in ("Dashboard", "AI Research", "Agent Debate", "Paper Portfolio", "Risk Manager", "Competition Desk"):
                self.assertIn(page, options)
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
