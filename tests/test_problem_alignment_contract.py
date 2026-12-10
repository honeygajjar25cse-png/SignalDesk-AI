"""Guardrails for visible PromptWaves requirement traceability."""
from pathlib import Path
import unittest


APP_PATH = Path(__file__).resolve().parents[1] / "app.py"
README_PATH = Path(__file__).resolve().parents[1] / "README.md"


class ProblemAlignmentContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = APP_PATH.read_text(encoding="utf-8")
        cls.readme = README_PATH.read_text(encoding="utf-8")

    def test_dashboard_maps_all_eight_promptwaves_requirements(self):
        requirements = (
            "**Research**", "**Debates**", "**Forecasts**", "**Citations**",
            "**Manipulation resistance**", "**Risk management**",
            "**Explainability**", "**Guardrails**",
        )
        for requirement in requirements:
            with self.subTest(requirement=requirement):
                self.assertIn(requirement, self.app)

    def test_dashboard_discloses_important_partial_capabilities(self):
        limitations = (
            "not independent models",
            "not independently authenticated",
            "not proof of falsehood",
            "not proven calibrated",
            "manual",
            "English-only",
            "No real orders",
        )
        for limitation in limitations:
            with self.subTest(limitation=limitation):
                self.assertIn(limitation.casefold(), self.app.casefold())

    def test_readme_explains_requirement_traceability(self):
        self.assertIn("## PromptWaves requirement traceability", self.readme)
        self.assertIn("calibration remains unproven", self.readme)
        self.assertIn("source authenticity is not independently established", self.readme)


if __name__ == "__main__":
    unittest.main()
