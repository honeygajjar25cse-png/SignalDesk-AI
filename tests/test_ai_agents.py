import io
import json
import unittest
import urllib.error
from unittest.mock import patch

from ai_agents import (
    AgentProviderError,
    _call_gemini,
    _clean_agent_output,
    _extract_json,
    run_multi_agent_debate,
)


class AIAgentTests(unittest.TestCase):
    def test_extract_json_from_plain_and_fenced_output(self):
        self.assertEqual(_extract_json('{"stance":"BULLISH"}')["stance"], "BULLISH")
        self.assertEqual(_extract_json('```json\n{"stance":"BEARISH"}\n```')["stance"], "BEARISH")

    def test_invalid_json_and_non_object_json_raise_provider_error(self):
        with self.assertRaises(AgentProviderError):
            _extract_json("not json")
        with self.assertRaises(AgentProviderError):
            _extract_json("[1, 2, 3]")

    def test_call_gemini_rejects_missing_key_and_unsafe_model(self):
        with self.assertRaisesRegex(AgentProviderError, "API key is missing"):
            _call_gemini("", "model", "prompt")
        with self.assertRaisesRegex(AgentProviderError, "unsupported characters"):
            _call_gemini("key", "../unsafe", "prompt")

    @patch("ai_agents.urllib.request.urlopen")
    def test_call_gemini_parses_valid_provider_response(self, urlopen):
        payload = {
            "candidates": [{
                "content": {"parts": [{"text": '{"stance":"BULLISH"}'}]}
            }]
        }
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(payload).encode("utf-8")
        result = _call_gemini(" key ", "gemini-test", "prompt")
        self.assertEqual(result["stance"], "BULLISH")
        urlopen.assert_called_once()
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 40)

    @patch("ai_agents.urllib.request.urlopen")
    def test_call_gemini_rejects_oversized_response(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = b"x" * 1_000_001
        with self.assertRaisesRegex(AgentProviderError, "1 MB safety limit"):
            _call_gemini("key", "gemini-test", "prompt")

    @patch("ai_agents.urllib.request.urlopen")
    def test_call_gemini_reports_invalid_json_and_missing_candidate(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = b"not json"
        with self.assertRaisesRegex(AgentProviderError, "unreadable response"):
            _call_gemini("key", "gemini-test", "prompt")
        response.read.return_value = b'{"candidates":[]}'
        with self.assertRaisesRegex(AgentProviderError, "usable candidate"):
            _call_gemini("key", "gemini-test", "prompt")

    @patch("ai_agents.urllib.request.urlopen")
    def test_call_gemini_normalizes_http_and_network_errors(self, urlopen):
        http_error = urllib.error.HTTPError(
            "https://example.test", 429, "quota", None, io.BytesIO(b"quota exceeded")
        )
        urlopen.side_effect = http_error
        with self.assertRaisesRegex(AgentProviderError, "HTTP 429"):
            _call_gemini("key", "gemini-test", "prompt")
        urlopen.side_effect = urllib.error.URLError("offline")
        with self.assertRaisesRegex(AgentProviderError, "Could not reach Gemini"):
            _call_gemini("key", "gemini-test", "prompt")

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

    def test_clean_agent_output_bounds_text_and_ignores_malformed_lists(self):
        result = _clean_agent_output(
            {
                "stance": "B" * 100,
                "summary": "S" * 2000,
                "key_points": "not a list",
                "uncertainties": None,
                "cited_record_ids": ["allowed", "not-allowed"],
            },
            {"allowed"},
        )
        self.assertEqual(len(result["stance"]), 80)
        self.assertEqual(len(result["summary"]), 1800)
        self.assertEqual(result["key_points"], [])
        self.assertEqual(result["uncertainties"], [])
        self.assertEqual(result["cited_record_ids"], ["allowed"])

    def test_role_provider_failure_is_not_silently_replaced(self):
        with patch("ai_agents._call_gemini", side_effect=AgentProviderError("provider down")):
            with self.assertRaisesRegex(AgentProviderError, "provider down"):
                run_multi_agent_debate("test-key", "ABC", {}, [])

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

    def test_judge_probability_string_and_boolean_are_rejected(self):
        for probability in ("0.75", True):
            fake = {
                "stance": "UNRESOLVED", "summary": "Need more evidence.",
                "key_points": [], "uncertainties": [], "cited_record_ids": [],
                "probability_up": probability,
            }
            with self.subTest(probability=probability):
                with patch("ai_agents._call_gemini", return_value=fake):
                    result = run_multi_agent_debate("test-key", "ABC", {}, [])
                self.assertIsNone(result["judge"]["probability_up"])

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
