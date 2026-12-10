import unittest
from unittest.mock import patch

from ai_agents import (
    AgentProviderError,
    _clean_agent_output,
    _extract_json,
    run_multi_agent_debate,
)


class AIAgentTests(unittest.TestCase):
    def test_extract_json_from_plain_and_fenced_output(self):
        self.assertEqual(_extract_json('{"stance":"BULLISH"}')["stance"], "BULLISH")
        self.assertEqual(_extract_json('```json\n{"stance":"BEARISH"}\n```')["stance"], "BEARISH")

    def test_invalid_json_raises_provider_error(self):
        with self.assertRaises(AgentProviderError):
            _extract_json("not json")

    def test_citations_are_restricted_to_supplied_record_ids(self):
        result = _clean_agent_output(
            {
                "stance": "MIXED",
                "summary": "Conflicting material.",
                "cited_record_ids": ["evidence-1", "invented-id"],
                "key_points": ["Point one"],
            },
            {"evidence-1"},
        )
        self.assertEqual(result["cited_record_ids"], ["evidence-1"])
        self.assertEqual(result["key_points"], ["Point one"])

    def test_four_role_calls_produce_judge_and_transparency_note(self):
        fake = {
            "stance": "UNRESOLVED",
            "summary": "Insufficient evidence.",
            "key_points": ["Need primary filings."],
            "uncertainties": ["Source authenticity."],
            "cited_record_ids": ["e1"],
            "probability_up": 0.52,
        }
        with patch("ai_agents._call_gemini", return_value=fake) as call:
            result = run_multi_agent_debate(
                "test-key",
                "ABC",
                {"momentum_pct": 1.2},
                [{"record_id": "e1", "passage": "Revenue grew."}],
            )
        self.assertEqual(call.call_count, 4)
        self.assertEqual(set(result["roles"]), {"Bull", "Bear", "Skeptic"})
        self.assertEqual(result["judge"]["probability_up"], 0.52)
        self.assertIn("not four independent models", result["note"])

    def test_non_finite_judge_probability_is_discarded(self):
        fake = {
            "stance": "UNRESOLVED",
            "summary": "Insufficient evidence.",
            "key_points": [],
            "uncertainties": [],
            "cited_record_ids": [],
            "probability_up": float("nan"),
        }
        with patch("ai_agents._call_gemini", return_value=fake):
            result = run_multi_agent_debate("test-key", "ABC", {}, [])
        self.assertIsNone(result["judge"]["probability_up"])

    def test_extremely_large_probability_is_discarded(self):
        fake = {
            "stance": "UNRESOLVED", "summary": "Need more evidence.",
            "key_points": [], "uncertainties": [], "cited_record_ids": [],
            "probability_up": 10 ** 1000,
        }
        with patch("ai_agents._call_gemini", return_value=fake):
            result = run_multi_agent_debate("test-key", "ABC", {}, [])
        self.assertIsNone(result["judge"]["probability_up"])

    def test_citations_cannot_reference_records_omitted_from_bounded_context(self):
        records = [
            {"record_id": f"e{i}", "passage": "A source passage."}
            for i in range(1, 10)
        ]
        fake = {
            "stance": "UNRESOLVED", "summary": "Need more evidence.",
            "key_points": [], "uncertainties": [],
            "cited_record_ids": ["e9"],
        }
        with patch("ai_agents._call_gemini", return_value=fake):
            result = run_multi_agent_debate("test-key", "ABC", {}, records)
        self.assertEqual(result["roles"]["Bull"]["cited_record_ids"], [])
        self.assertEqual(result["judge"]["cited_record_ids"], [])

    def test_three_role_calls_and_one_judge_call_are_made(self):
        fake = {
            "stance": "UNRESOLVED", "summary": "Need more evidence.",
            "key_points": [], "uncertainties": [], "cited_record_ids": [],
        }
        with patch("ai_agents._call_gemini", return_value=fake) as call:
            result = run_multi_agent_debate("test-key", "ABC", {}, [])
        self.assertEqual(call.call_count, 4)
        self.assertEqual(set(result["roles"]), {"Bull", "Bear", "Skeptic"})


if __name__ == "__main__":
    unittest.main()
