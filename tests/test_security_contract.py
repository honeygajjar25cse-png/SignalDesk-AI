"""Security regression checks for untrusted inputs and rendered links."""
import ast
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app.py"


class SecurityContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = APP.read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)

    def test_market_provider_is_guarded_by_ticker_normalization(self):
        market_source = (ROOT / "market_data.py").read_text(encoding="utf-8")
        market_tree = ast.parse(market_source)
        target = next(
            node for node in ast.walk(market_tree)
            if isinstance(node, ast.FunctionDef) and node.name == "fetch_history_data"
        )
        calls = [
            node for node in ast.walk(target)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "yf"
            and node.func.attr == "Ticker"
        ]
        self.assertEqual(len(calls), 1)
        normalization_lines = [
            node.lineno for node in ast.walk(target)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "normalize_ticker_symbol"
        ]
        self.assertTrue(normalization_lines)
        self.assertLess(min(normalization_lines), calls[0].lineno)

    def test_research_symbol_is_escaped_before_custom_html_rendering(self):
        self.assertIn("{escape(symbol)}", self.source)
        self.assertIn("{escape(stock)}", self.source)

    def test_user_submitted_source_links_use_validated_link_buttons(self):
        self.assertIn('st.link_button("Open submitted source"', self.source)
        self.assertIn('st.link_button("Open cited source"', self.source)
        self.assertNotIn('st.markdown(f"[Open submitted source]', self.source)
        self.assertNotIn('st.markdown(f"[Open original source]', self.source)

    def test_user_submitted_evidence_fields_have_size_limits(self):
        self.assertIn("len(claim.strip()) > 500", self.source)
        self.assertIn("len(source_title.strip()) > 200", self.source)
        self.assertIn("len(passage.strip()) > 5000", self.source)
        self.assertIn("len(trace_excerpt.strip()) > 5000", self.source)
        self.assertIn("len(st.session_state.watchlist) >= 20", self.source)

    def test_ai_citations_are_limited_to_the_sent_evidence_subset(self):
        ai_source = (ROOT / "ai_agents.py").read_text(encoding="utf-8")
        self.assertIn('for item in evidence_records[:8]', ai_source)
        self.assertIn('allowed_ids = {item["record_id"] for item in safe_evidence', ai_source)
        self.assertIn('response.read(1_000_001)', ai_source)
        self.assertIn('response exceeded the 1 MB safety limit', ai_source)


if __name__ == "__main__":
    unittest.main()
